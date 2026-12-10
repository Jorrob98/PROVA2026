"""Read-only Windows runner sampler for Patente Studio title handoff.

Classifies the installed app's dedicated title and public class prefix.
Never writes raw titles, process command lines, filesystem paths, or markers.
It does not close windows, touch the profile, or infer a restart from HTTP.
"""
import ctypes
import os
import pathlib
import re
import sys
import time
from ctypes import wintypes

PREFIX="Patente Studio — Acquisizione rapida · "
RE_MARKER=re.compile(r'[A-Za-z0-9_-]{8,32}\Z')
RE_LAUNCH=re.compile(r'Avvio finestra Edge \(launcher PID [0-9]+, sessione ([A-Za-z0-9_-]{8,32})\)')

def category(title, window_class, known):
    is_chromium=window_class.startswith('Chrome_WidgetWin')
    if title==PREFIX.strip(' ·') or title=='Patente Studio':
        return 'neutral-title' if is_chromium else 'ignored'
    if not title.startswith(PREFIX): return 'ignored'
    marker=title.removeprefix(PREFIX)
    if not RE_MARKER.fullmatch(marker):
        return 'unsupported-title-shape' if is_chromium else 'ignored'
    if not is_chromium: return 'expected-title-unexpected-class' if marker in known else 'ignored'
    if not known: return 'unmapped-marker'
    if marker==known[-1]: return 'latest-marker'
    if marker in known: return 'earlier-marker'
    return 'unmapped-marker'

def windows(known):
    user32=ctypes.WinDLL('user32',use_last_error=True)
    cb_type=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    user32.EnumWindows.argtypes=(cb_type,wintypes.LPARAM)
    user32.EnumWindows.restype=wintypes.BOOL
    user32.IsWindowVisible.argtypes=(wintypes.HWND,)
    user32.IsWindowVisible.restype=wintypes.BOOL
    for func in (user32.GetWindowTextW,user32.GetClassNameW):
        func.argtypes=(wintypes.HWND,wintypes.LPWSTR,ctypes.c_int)
        func.restype=ctypes.c_int
    buckets={}
    @cb_type
    def add(hwnd,_):
        title=ctypes.create_unicode_buffer(514)
        if not user32.GetWindowTextW(hwnd,title,len(title)): return True
        cls=ctypes.create_unicode_buffer(129)
        if not user32.GetClassNameW(hwnd,cls,len(cls)): return True
        cat=category(title.value,cls.value,known)
        if cat!='ignored':
            label=cat+('-visible' if user32.IsWindowVisible(hwnd) else '-hidden')
            buckets[label]=buckets.get(label,0)+1
        return True
    if not user32.EnumWindows(add,0): raise OSError('EnumWindows failed')
    return buckets

def run(log):
    if os.name!='nt' or os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('GITHUB_REPOSITORY')!='Jorrob98/PROVA2026' or os.environ.get('GITHUB_REF')!='refs/heads/patente-windows-elenco-tablet-lab-20261210':
        raise RuntimeError('Trace only on the approved disposable Windows runner')
    lab=pathlib.Path(os.environ['RUNNER_TEMP']).resolve()
    target=pathlib.Path(log).resolve()
    if not target.is_relative_to(lab) or target.name!='avvio.log': raise RuntimeError('Trace requires isolated startup log')
    start=time.monotonic()
    previous=None
    while time.monotonic()-start<70:
        try: source=target.read_text(encoding='utf-8',errors='replace')[-32768:]
        except (FileNotFoundError,PermissionError): source=''
        launch=RE_LAUNCH.findall(source)
        exit_count=source.count('Processo di avvio Edge terminato (possibile handoff)')
        change=(len(launch),exit_count,windows(launch))
        if change!=previous:
            print('TRACE',round(time.monotonic()-start,2),change,flush=True)
            previous=change
        time.sleep(.20)

def self_test():
    a='Alpha000001';b='Beta0000002';c='Gamma000003';w='Chrome_WidgetWin_1'
    for title,cls,sessions,wanted in [
        (PREFIX+b,w,[a,b],'latest-marker'),(PREFIX+a,w,[a,b],'earlier-marker'),
        (PREFIX+c,w,[a,b],'unmapped-marker'),(PREFIX+c,w,[],'unmapped-marker'),
        (PREFIX+b,'OtherClass',[a,b],'expected-title-unexpected-class'),
        (PREFIX+b+' - extra',w,[a,b],'unsupported-title-shape'),
        ('Unrelated private window',w,[a,b],'ignored'),
        ('Patente Studio',w,[a,b],'neutral-title'),
        ('Patente Studio — Acquisizione rapida',w,[a,b],'neutral-title'),
    ]: assert category(title,cls,sessions)==wanted
    print('9 classifications passed; no Windows runtime executed')

if __name__=='__main__':
    if len(sys.argv)==2 and sys.argv[1]=='--self-test': self_test()
    elif len(sys.argv)==2: run(sys.argv[1])
    else: raise SystemExit('Specify an isolated avvio.log or --self-test')
