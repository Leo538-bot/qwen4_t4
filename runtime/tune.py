"""Finite, local first-boot profile selection for Qwen4-35B-A3B on a single T4."""
import re
import http.client
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time
from contextlib import contextmanager

MODEL = 'qwen4-35b-a3b'
PORT = 18081
STATE = Path('/opt/qwen4/data/t4-tuning.json')
MIB = 1024**2
SIZES = (32768, 65536, 131072, 196608, 262144, 524288)


def number(key, default, low, high):
    value = int(os.getenv(key, default))
    if not low <= value <= high:
        raise ValueError(f'{key} outside {low}..{high}')
    return value


def profiles(limit, threads):
    # name -> context, KV type, threads, batch, microbatch
    result = {}
    def add(size, kv, t, b=1024, u=256):
        result[f'{size//1024}k-{kv}-t{t}-b{b}-u{u}'] = (size, kv, t, b, u)
    for size in SIZES:
        if min(limit, 131072) <= size <= limit:
            if size <= 262144:
                add(size, 'f16', threads)
            add(size, 'q8_0', threads)
    return result


def variants(p, cpus):
    size, kv, t, b, u = p
    out = {}
    for n, batch, micro in [(max(1, t//2), b, u), (min(cpus,t+4), b, u),
                             (t, 512, 128), (t, 2048, 512)]:
        out[f'{size//1024}k-{kv}-t{n}-b{batch}-u{micro}'] = (size, kv, n, batch, micro)
    return out


def command(p, public=False):
    ctx, kv, threads, batch, micro = p
    origins = os.getenv('T4_LAN_ORIGINS') if public else None
    if origins and not re.fullmatch('[0-9a-f]{64}', os.getenv('LLAMA_API_KEY', '')):
        raise ValueError('Refusing LAN access without a valid API key')
    return ['/app/llama-server', '--host', '0.0.0.0' if public else '127.0.0.1',
            '--port', '8080' if public else str(PORT), '--cors-origins', origins or 'localhost',
            '--alias', MODEL, '--model', sys.argv[1], '--mmproj', sys.argv[2],
            '--device', 'CUDA0', '--fit', 'on', '--fit-target', str(FIT),
            '--ctx-size', str(ctx), '--parallel', '1', '--threads', str(threads),
            '--threads-batch', str(threads), '--batch-size', str(batch),
            '--ubatch-size', str(micro), '--flash-attn', 'on',
            '--cache-type-k', kv, '--cache-type-v', kv, '--cache-ram', '1024',
            '--load-mode', 'none', '--lazy-mode', 'off', '--jinja', '--reasoning', 'off',
            '--image-min-tokens', '1024', '--image-max-tokens', '2048',
            '--temp', '0.6', '--top-p', '0.8', '--top-k', '20', '--min-p', '0',
            '--presence-penalty', '0', '--repeat-penalty', '1']


def headroom():
    mem = Path('/proc/meminfo').read_text()
    avail = int(mem.split('MemAvailable:')[1].split()[0]) // 1024
    try:
        base = Path('/sys/fs/cgroup')
        cap = int((base/'memory.max').read_text())
        used = int((base/'memory.current').read_text())
        inactive = int((base/'memory.stat').read_text().split('inactive_file ')[1].split()[0])
        avail = min(avail, (cap-used+inactive)//MIB)
    except (OSError, ValueError, IndexError):
        pass
    return avail


def request(path, data=None, timeout=180, port=PORT):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=timeout)
    try:
        headers = {'Content-Type': 'application/json'}
        if os.getenv('LLAMA_API_KEY'):
            headers['Authorization'] = 'Bearer ' + os.environ['LLAMA_API_KEY']
        conn.request('GET' if data is None else 'POST', path,
                     None if data is None else json.dumps(data).encode(),
                     headers)
        r = conn.getresponse()
        raw = r.read()
        if r.status != 200:
            raise RuntimeError(f'{path} HTTP {r.status}: {raw[:160]!r}')
        return json.loads(raw)
    finally:
        conn.close()


def terminate(proc):
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


@contextmanager
def instance(p, stats, public=False):
    start = time.monotonic()
    proc = subprocess.Popen(command(p, public))
    stop = threading.Event()
    port = 8080 if public else PORT

    def watch():
        while not stop.is_set():
            avail = headroom()
            stats['min_free_mib'] = min(avail, stats.get('min_free_mib', avail))
            if avail < 4096:
                stats['memory_guard'] = True
                proc.kill()
                return
            stop.wait(1)

    guard = threading.Thread(target=watch, daemon=True)
    guard.start()
    try:
        while True:
            if proc.poll() is not None:
                raise RuntimeError(f'server exit {proc.returncode}')
            if time.monotonic()-start > 1200:
                raise TimeoutError('start timeout')
            try:
                if request('/health', timeout=4, port=port).get('status') == 'ok':
                    break
            except (OSError, RuntimeError, http.client.HTTPException):
                pass
            time.sleep(2)
        actual = request('/props', port=port)['default_generation_settings']['n_ctx']
        if actual != p[0]:
            raise RuntimeError(f'wrong context {actual}')
        stats['load_s'] = round(time.monotonic()-start, 2)
        if public:
            stop.set()
            guard.join()
        yield proc
    finally:
        stop.set()
        guard.join()
        terminate(proc)


def chat(prompt, timeout=180):
    return request('/v1/chat/completions',
                   {'model': MODEL, 'messages': [{'role': 'user', 'content': prompt}],
                    'max_tokens': 128, 'temperature': 0, 'seed': 42, 'cache_prompt': False},
                   timeout)


def bench():
    warm = chat('Was ist 17 mal 23? Antworte nur mit der Zahl.')
    if warm['choices'][0]['message']['content'].strip().rstrip('.') != '391':
        raise ValueError('wrong warmup answer')
    samples = []
    for i in range(2):
        r = request('/completion', {'prompt': f'{i}: ' + 'Der rote Zug kommt am Bahnhof an. '*192,
                    'n_predict': 64, 'seed': 42, 'temperature': 0, 'ignore_eos': True,
                    'cache_prompt': False}, 420)
        t = r['timings']
        if t['predicted_n'] != 64 or t['prompt_n'] < 1000:
            raise ValueError('incomplete benchmark')
        rates = [float(t[k]) for k in ('prompt_per_second', 'predicted_per_second')]
        if not all(math.isfinite(x) and x > 0 for x in rates):
            raise ValueError('bad timings')
        samples.append(rates)
    # Modelled seconds for processing 2048 tokens and generating 128.
    cost = sum(2048/a + 128/b for a,b in samples)/len(samples)
    return {'samples_pp_tg': samples, 'cost_s': round(cost, 4)}


def retrieval(ctx):
    codes = ['AHORN-817263', 'BIBER-492751', 'FALKE-638194']
    n = ctx//30
    for _ in range(6):
        lines = []
        marks = {int(n*f): i for i,f in enumerate((0.1, 0.5, 0.9))}
        for i in range(n):
            if i in marks:
                k = marks[i]
                lines.append(f'Sonderprojekt {k+1}: Der verbindliche Prüfcode lautet {codes[k]}.')
            lines.append(f'Protokoll {i}: Raum {i%97}, Temperatur {18+i%9} Grad. Heute keine besonderen Ereignisse.')
        text = '\n'.join(lines)+'\nNenne nur die drei Prüfcodes der Sonderprojekte 1, 2 und 3 in dieser Reihenfolge.'
        count = len(request('/tokenize', {'content': text}, 300)['tokens'])
        if ctx*.90 <= count <= ctx*.96:
            break
        n = max(10, int(n*ctx*.93/count))
    else:
        raise ValueError('token sizing failed')
    r = chat(text, 14400)
    answer = r['choices'][0]['message']['content']
    used = r['usage']['prompt_tokens']
    if not ctx*.90 <= used <= ctx or not all(c in answer for c in codes) or not (
            answer.index(codes[0]) < answer.index(codes[1]) < answer.index(codes[2])):
        raise ValueError('long-context retrieval failed')
    return used


def save(state):
    tmp = STATE.with_suffix('.tmp')
    with tmp.open('w') as f:
        json.dump(state, f, indent=2, allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, STATE)


def rank(rows, pool):
    def score(key):
        ctx, kv, *_ = pool[key]
        return rows[key]['cost_s'] / (1.20**math.log2(ctx/131072)) * (1 if kv=='f16' else 1.03)
    return sorted((k for k in pool if rows.get(k, {}).get('status') == 'ok'), key=score)


def select(state, pool, cpus):
    rows = state['tests']

    def trial(k, long=False):
        row = rows.setdefault(k, {})
        row['status'] = 'interrupted'
        save(state)  # container-level OOM: skip this trial on restart
        print('[T4]', 'Long test' if long else 'Benchmark', k)
        try:
            with instance(pool[k], row):
                if long:
                    row['verified_tokens'] = retrieval(pool[k][0])
                else:
                    row.update(bench())
            row['status'] = 'ok'
        except Exception as e:
            row.update(status='failed', reason=str(e)[:250])
            if long and isinstance(e, ValueError):
                for other in pool:
                    if pool[other][:2] == pool[k][:2] and rows[other]['status'] == 'ok':
                        rows[other].update(status='rejected', reason='same context and cache as '+k)
        save(state)
        print('[T4]', k, row)

    for k in list(pool):
        if k not in rows:
            trial(k)
    # Lock stage 2 to its original seed even if a later long test fails.
    if 'seed' not in state:
        order = rank(rows, pool)
        if not order:
            return []
        state['seed'] = order[0]
        save(state)
    pool.update(variants(pool[state['seed']], cpus))
    for k in pool:
        if k not in rows:
            trial(k)
    for k in rank(rows, pool):
        if rows[k]['status'] != 'ok':
            continue
        if not rows[k].get('verified_tokens'):
            trial(k, True)
        if rows[k]['status'] == 'ok':
            state['winner'] = k
            save(state)
            return [k]
    return []


def main():
    global FIT
    FIT = number('FIT_MIB', 1536, 512, 8192)
    cpus = len(os.sched_getaffinity(0))
    threads = min(cpus, number('THREADS', 8, 1, 256))
    mode = os.getenv('AUTO_TUNE','on')
    if mode == 'off':
        ctx = number('CTX_SIZE',131072,4096,1048576)
        os.execv('/app/llama-server',command((ctx,'f16',threads,1024,256),True))
    if mode != 'on':
        raise ValueError('AUTO_TUNE must be on or off')
    limit = number('MAX_CTX',262144,32768,524288)
    if limit not in SIZES:
        raise ValueError(f'MAX_CTX must be one of {SIZES}')
    pool = profiles(limit, threads)
    # Preserve the v1.1 profile fingerprint across transport-only changes.
    # Bump this revision when the benchmark, model settings or scoring change.
    tuning_revision = '57e4b9b9a1d5be54dad036adfdcc6b63200a3950a2712373e7c74cfb668c4bde'
    key = [tuning_revision, os.getenv('QWEN_DEVICE'),
           os.getenv('TUNE_ID','1'), cpus, threads, FIT, limit]
    state = {'key': key, 'tests': {}}
    try:
        previous = json.loads(STATE.read_text())
        if previous.get('key') == key and isinstance(previous.get('tests'), dict):
            state = previous
    except (OSError, ValueError, AttributeError):
        pass
    while True:
        winners = select(state, pool.copy(), cpus)
        fallback = not winners
        if fallback:
            label = 'emergency-32k'
            settings = (32768, 'f16', threads, 512, 128)
            print('[T4] No verified candidate. Trying unverified 32k fallback.')
        else:
            label = winners[0]
            options = {**pool, **variants(pool[state['seed']], cpus)}
            settings = options[label]
        print('[T4] Starting', label, settings)
        try:
            with instance(settings, {}, True) as proc:
                print('[T4] Ready:', label)
                code = proc.wait()
                if code == 0:
                    return
                raise RuntimeError(f'server exit {code}')
        except Exception as exc:
            if fallback:
                raise
            print('[T4] Failed:', label, exc)
            state['tests'][label].update(status='failed', reason=str(exc)[:250])
            state.pop('winner', None)
            save(state)


if __name__ == '__main__':
    def shutdown(*_):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    main()
