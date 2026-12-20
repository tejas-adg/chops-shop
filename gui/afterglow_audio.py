"""Afterglow Display: bounded, in-memory analysis of the system playback mix.

The only source admitted is the monitor advertised by the selected output
sink.  The default recording source is never opened.  If there is no usable
sound server or no output, the display returns to its quiet ring.
"""
from array import array
import json
import math
import os
import select
import shutil
import subprocess
import sys
import threading
import time

BAND_COUNT = 48
RATE = 24000
N = 2048
PCM_BYTES = N * 2
HOP_BYTES = 768 * 2  # Overlap 85 ms windows; publish a fresh spectrum every 32 ms.
MIN_HZ = 48
MAX_HZ = 10500
ZERO = (0.0,) * BAND_COUNT


class SpectrumAnalysis:
    """Hann-windowed radix-2 FFT; no third-party dependencies or audio files."""

    def __init__(self):
        self.window = [0.5 - 0.5 * math.cos(math.tau*i/(N-1)) for i in range(N)]
        depth = (N-1).bit_length()
        self.order = [int(f'{i:0{depth}b}'[::-1], 2) for i in range(N)]
        self.twiddle = tuple(complex(math.cos(math.tau*i/N), -math.sin(math.tau*i/N))
                             for i in range(N//2))
        centers = [MIN_HZ*(MAX_HZ/MIN_HZ)**(i/(BAND_COUNT-1))*N/RATE
                   for i in range(BAND_COUNT)]
        ratio = math.sqrt((MAX_HZ/MIN_HZ)**(1/(BAND_COUNT-1)))
        self.bins = [(center, math.ceil(center/ratio), math.ceil(center*ratio))
                     for center in centers]

    def analyze(self, pcm):
        if len(pcm) != PCM_BYTES:
            return ZERO
        samples = array('h', pcm)
        if sys.byteorder != 'little':
            samples.byteswap()
        # Silence gate, including quantization noise at very low volume.
        if max(abs(s) for s in samples) < 15:
            return ZERO
        z = [samples[i]*self.window[i] for i in self.order]
        size = 2
        while size <= N:
            half = size//2
            step = N//size
            for base in range(0,N,size):
                for i in range(half):
                    a = base+i
                    b = a+half
                    phase = z[b]*self.twiddle[i*step]
                    z[a],z[b] = z[a]+phase,z[a]-phase
            size *= 2
        norm = 4/(N*32768)
        mag = [abs(x)*norm for x in z[:N//2]]
        bands = []
        for center,lo,hi in self.bins:
            low = int(center)
            fraction = center-low
            level = max(mag[low]*(1-fraction)+mag[low+1]*fraction,
                        max(mag[lo:hi],default=0))
            db = 20*math.log10(max(level,1e-8))
            bands.append(min(1.0,max(0.0,(db+59)/54)))
        return tuple(bands)


class OutputSpectrum:
    """Background, continuously reselectable monitor; bands() does not block."""

    def __init__(self):
        self._level = ZERO
        self._stamp = 0.0
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._child = None

    def start(self):
        with self._lock:
            if self._thread is not None:
                return
            self._thread = threading.Thread(target=self._run, name='afterglow-output',
                                            daemon=True)
            self._thread.start()

    def bands(self):
        if time.monotonic()-self._stamp > 0.35:
            return ZERO
        return self._level

    def close(self):
        self._stop.set()
        with self._lock:
            child = self._child
        if child is not None:
            child.terminate()

    @staticmethod
    def _query(pactl,*args):
        return subprocess.check_output([pactl,*args],text=True,
                                       stderr=subprocess.DEVNULL,timeout=1.5).strip()

    def _monitor(self,pactl):
        sink = self._query(pactl,'get-default-sink')
        if not sink or '\n' in sink:
            return None
        sinks = json.loads(self._query(pactl,'--format=json','list','sinks'))
        sources = self._query(pactl,'list','short','sources')
        names = {fields[1] for line in sources.splitlines() if len(fields := line.split()) >= 2}
        for entry in sinks:
            if entry.get('name') != sink:
                continue
            # Pulse reports the monitor by name. Some servers expose the
            # source index instead; the standard sink.monitor name must exist.
            monitor = entry.get('monitor_source')
            expected = sink+'.monitor'
            if expected in names and (monitor is None or not isinstance(monitor,str)
                                      or monitor == expected or monitor.isdecimal()):
                return expected
        return None

    def _run(self):
        pactl,parec = shutil.which('pactl'),shutil.which('parec')
        if not pactl or not parec:
            return
        dsp = SpectrumAnalysis()
        while not self._stop.is_set():
            try:
                monitor = self._monitor(pactl)
                if monitor:
                    self._capture(pactl,parec,monitor,dsp)
            except (OSError,ValueError,TypeError,AttributeError,subprocess.SubprocessError):
                pass
            self._level = ZERO
            self._stop.wait(1.0)

    def _capture(self,pactl,parec,monitor,dsp):
        child = subprocess.Popen(
            [parec,'--raw',f'--device={monitor}','--format=s16le',f'--rate={RATE}',
             '--channels=1','--latency-msec=40','--process-time-msec=20',
             '--client-name=Afterglow Display','--stream-name=System output monitor'],
            stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        with self._lock:
            self._child = child
        pending = bytearray()
        next_check = time.monotonic()+2
        try:
            fd = child.stdout.fileno()
            while not self._stop.is_set():
                now = time.monotonic()
                if now >= next_check:
                    # Restart on default output changes; still never use a mic.
                    if self._monitor(pactl) != monitor:
                        break
                    next_check = time.monotonic()+2
                if not select.select([fd],[],[],0.2)[0]:
                    continue
                block = os.read(fd,PCM_BYTES)
                if not block:
                    break
                pending.extend(block)
                while len(pending) >= PCM_BYTES:
                    fresh = dsp.analyze(pending[:PCM_BYTES])
                    del pending[:HOP_BYTES]
                    self._level = tuple((0.18*old+0.82*new) if new>old else (0.70*old+0.30*new)
                                        for old,new in zip(self._level,fresh))
                    self._stamp = time.monotonic()
        finally:
            child.stdout.close()
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=0.6)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            with self._lock:
                self._child = None
