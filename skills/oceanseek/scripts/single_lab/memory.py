"""Compute a complete memory budget for a fresh OceanSeek Compose stack."""
import argparse
import json
import os
import platform
import subprocess
from pathlib import Path
import re
import sys

MIN_GIB = 6
RECOMMENDED_GIB = 23
OVERLAY = 'compose.memory.yaml'


def parse_budget(text):
    match = re.fullmatch(r'([0-9]+)(?:g|gib)?', text, re.I)
    if not match:
        raise argparse.ArgumentTypeError('Use a whole number of GiB, for example 20G.')
    gib = int(match.group(1))
    if gib < MIN_GIB:
        raise argparse.ArgumentTypeError('The minimum Compose budget is %d GiB, short by %d GiB.' %
                                         (MIN_GIB, MIN_GIB - gib))
    return gib


def choose_budget(available, requested=None):
    """Use the target's allocatable whole GiB. Never resize an explicit request."""
    gib = requested
    if gib is None:
        gib = RECOMMENDED_GIB if available >= RECOMMENDED_GIB else MIN_GIB
    if gib < MIN_GIB:
        raise ValueError('Minimum Compose budget is %d GiB' % MIN_GIB)
    if gib > available:
        raise ValueError('Compose needs %d GiB, only %d GiB available (short by %d GiB)' %
                         (gib, available, gib - available))
    return gib


def _read(*command):
    try:
        return subprocess.check_output(command, universal_newlines=True, timeout=30).strip()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        raise ValueError('OrbStack probe failed: %s %s' % command[:2]) from exc


def orbstack_budget(requested=None):
    """Use only a local Intel Mac's running OrbStack VM for this trial exception."""
    if (sys.platform != 'darwin' or platform.machine() != 'x86_64' or
            os.environ.get('DOCKER_HOST') or _read('docker', 'context', 'show') != 'orbstack'):
        raise ValueError('Expected a local Intel Mac with the orbstack Docker context')
    socket = _read('docker', 'context', 'inspect', 'orbstack', '--format', '{{.Endpoints.docker.Host}}')
    if socket != 'unix://' + str(Path.home() / '.orbstack/run/docker.sock'):
        raise ValueError('Expected the local OrbStack Docker socket')
    config = _read('orbctl', 'config', 'show')
    if not re.search(r'^memory_mib: 6144$', config, re.M):
        raise ValueError('The OrbStack trial requires a configured 6144 MiB VM')
    docker = ('docker', '--context', 'orbstack')
    info = _read(*docker, 'info', '--format',
                 '{{.OperatingSystem}} {{.Architecture}} {{.NCPU}} {{.MemTotal}}')
    match = re.fullmatch(r'OrbStack x86_64 (\d+) (\d+)', info)
    if not match or int(match[1]) < 2 or not 5888 * 2**20 <= int(match[2]) <= 6 * 2**30:
        raise ValueError('Check the running Intel OrbStack VM: need 2+ CPUs and 6 GiB configured')

    # Execute only the locked client image by config ID, never an unverified local tag.
    lock = Path(__file__).with_name('images.lock').read_text()
    client = re.search(r'^compose (quay[.]io/sclorg/mariadb-\S+) \S+ (sha256:[0-9a-f]{64})$', lock, re.M)
    if not client:
        raise ValueError('Missing pinned Compose client in images.lock')
    sample = _read(*docker, 'run', '--rm', '--pull', 'never', '--network', 'none',
                   '--entrypoint', '/bin/sh', client[2], '-ec',
                   'cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/cpu.max; grep "^MemAvailable:" /proc/meminfo')
    free = re.fullmatch(r'max\nmax [0-9]+\nMemAvailable:\s+([0-9]+) kB', sample)
    if not free:
        raise ValueError('Cannot confirm unrestricted OrbStack cgroup and MemAvailable')
    kib = int(free[1])
    if kib > int(match[2]) // 1024:
        raise ValueError('MemAvailable exceeds Docker memory')
    if requested not in (None, MIN_GIB):
        return choose_budget(kib // 2**20, requested)
    # Leave the generic 6 GiB gate intact. Never count swap as available RAM.
    if kib < 5 * 2**20:
        raise ValueError('OrbStack trial needs 5120 MiB available, found %d MiB' % (kib // 1024))
    print('OrbStack: %s CPUs, 6144 MiB configured, %d MiB available. '
          '6 GiB is the sum of container limits, not available RAM.' %
          (match[1], kib // 1024), file=sys.stderr)
    return MIN_GIB


def warn_budget(gib):
    if gib >= RECOMMENDED_GIB:
        return
    message = ('WARNING: %d GiB is for short SQL validation only. Do not use it for '
               'stress testing, performance testing or production. Concurrent writes '
               'or large queries can trigger out-of-memory restarts.' % gib)
    if gib < 8:
        message += ' Observer has a 4 GiB internal minimum. Docker enforces the smaller container cap.'
    limits, _ = allocate(RECOMMENDED_GIB)
    other = sum(limits.values()) - limits['observer'] - 3 * limits['logservice-1'] - limits['minio']
    message += (' If you need to run a load test, let me know. I can check the available '
                'resources and increase the allocation. Standard Compose '
                'uses %d GiB total (Observer %d MiB, 3 LogServices at %d MiB each, '
                'MinIO %d MiB, other services %d MiB). Allow 4+ vCPUs and 250 GiB free SSD space.' %
                (RECOMMENDED_GIB, limits['observer'], limits['logservice-1'], limits['minio'], other))
    print(message, file=sys.stderr, flush=True)


def allocate(gib):
    """Return the container caps and the engine settings in MiB."""
    if gib < MIN_GIB:
        raise ValueError('Compose budget below %d GiB' % MIN_GIB)
    extra = max(0, gib - 12)
    limits = {
        'observer': 6144 + 512 * extra,
        'minio': 1024 + 128 * extra,
        'obagent': 256,
        'prometheus': 256,
        'alertmanager': 96,
        'cluster-network': 32,
        'credentials-init': 32,
        'host-info-init': 32,
        'minio-init': 64,
        'logservice-bootstrap': 96,
        'observer-bootstrap': 32,
    }
    # Keep part of each increment for process overhead and obshell.
    engines = {'observer': 5120 + 448 * extra}
    ls_cap, ls_engine = 1408 + 128 * extra, 1280 + 112 * extra
    if gib < 12:
        # The 4.6.3.1 Observer rejects memory_limit below 4 GiB at startup.
        # At 6 and 7 GiB, Docker enforces the lower physical cap.
        step = gib - 6
        limits.update({
            'observer': 3328 + 512 * step,
            'minio': 640 + 64 * step,
            'obagent': 96 + 32 * step,
            'prometheus': 96 + 32 * step,
            'alertmanager': 48,
            'cluster-network': 16,
            'host-info-init': 16,
            'minio-init': 48,
            'logservice-bootstrap': 64,
        })
        engines['observer'] = 4096 + max(0, gib - 8) * 256
        ls_cap, ls_engine = 576 + 128 * step, 512 + 128 * step
    for i in range(1, 4):
        name = 'logservice-%d' % i
        limits[name] = ls_cap
        engines[name] = ls_engine
    if sum(limits.values()) != gib * 1024:
        raise ValueError('Inconsistent Compose budget')
    return limits, engines


def render(gib):
    limits, engines = allocate(gib)
    lines = ['# OceanSeek %d GiB, for new volumes only' % gib, 'services:']
    for name, limit in limits.items():
        lines.extend(['  ' + name + ':', '    mem_limit: %dm' % limit])
        if name in engines:
            lines.extend(['    environment:', '      MEMORY_LIMIT: %dM' % engines[name]])
    return '\n'.join(lines) + '\n'


def verify(path):
    """Only allow a generated overlay, never arbitrary additional Compose keys."""
    if path.is_symlink() or not path.is_file():
        raise ValueError('Missing or unsafe ' + str(path))
    raw = path.read_bytes()
    match = re.match(rb'# OceanSeek ([0-9]+) GiB,', raw)
    if not match or raw != render(int(match.group(1))).encode():
        raise ValueError('Unexpected memory overlay')
    return int(match.group(1))


def check_model(gib, services):
    limits, engines = allocate(gib)
    if set(services) != set(limits):
        raise ValueError('Expected the 14-service OceanSeek Compose release')
    for name, limit in limits.items():
        service = services[name]
        if str(service.get('mem_limit')).lower() not in ('%dm' % limit, str(limit * 1024**2)):
            raise ValueError('Unexpected container limit for ' + name)
        env = service.get('environment', {})
        if isinstance(env, list):  # Compose v2.24 can emit merged variables as KEY=value.
            env = dict(item.split('=', 1) for item in env if '=' in item)
        if name in engines and env.get('MEMORY_LIMIT') != '%dM' % engines[name]:
            raise ValueError('Unexpected engine limit for ' + name)


def check_limits(gib, lines):
    """Validate the actual Docker limits, including exited initialization jobs."""
    expected, _ = allocate(gib)
    seen = set()
    for line in lines:
        name, cap = line.split()
        if name in seen or name not in expected or int(cap) != expected[name] * 1024**2:
            raise ValueError('Unexpected Docker limit for ' + name)
        seen.add(name)
    if seen != set(expected):
        raise ValueError('Missing Compose containers')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group()
    source.add_argument('--orbstack', action='store_true',
                        help='Probe a local 6 GiB Intel OrbStack VM for a short SQL trial')
    source.add_argument('--available', type=int, metavar='GiB',
                        help='Allocatable whole GiB on target. Auto-select 23G or 6G unless --memory is set.')
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument('--memory', type=parse_budget, help='Explicit total budget, e.g. 20G')
    mode.add_argument('--verify', action='store_true', help='Check the saved overlay')
    mode.add_argument('--check-model', action='store_true', help='Also read Compose config JSON on stdin')
    mode.add_argument('--check-limits', action='store_true', help='Read service and Docker limit in bytes on stdin')
    cli.add_argument('--output', type=Path, default=Path(OVERLAY))
    args = cli.parse_args()
    if args.verify or args.check_model or args.check_limits:
        if args.available is not None or args.orbstack:
            cli.error('Resource probes are for generation only')
        gib = verify(args.output)
        if args.check_model:
            check_model(gib, json.load(sys.stdin)['services'])
        if args.check_limits:
            check_limits(gib, sys.stdin)
        print('Verified Compose budget: %d GiB' % gib, flush=True)
        if args.check_limits:
            warn_budget(gib)
        return
    if args.orbstack:
        gib = orbstack_budget(args.memory)
    elif args.available is not None:
        gib = choose_budget(args.available, args.memory)
    elif args.memory is not None:
        gib = args.memory
    else:
        cli.error('Supply --available for automatic selection or --memory for an explicit budget')
    with args.output.open('x') as out:
        out.write(render(gib))
    print('Compose budget: %d GiB' % gib, flush=True)
    warn_budget(gib)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit('Compose memory: %s' % exc)
