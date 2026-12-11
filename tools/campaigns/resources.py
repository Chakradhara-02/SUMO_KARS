"""Read-only memory evidence for an owned worker tree; no process control."""
import ctypes
import json
import os
from pathlib import Path


def process_tree_memory(root_pid):
    """Sum Windows working sets and private commits, retaining partial errors.

    Summed working sets may double count shared pages. Private commit is not
    physical RAM. Neither measurement replaces the host-wide safety ceiling.
    """
    if os.name!='nt':return {'supported':False,'complete':False,'errors':['Windows sampler unavailable']}
    from ctypes import wintypes as w
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    psapi=ctypes.WinDLL('psapi',use_last_error=True)
    size=ctypes.c_size_t
    class Entry(ctypes.Structure):
        _fields_=[('dwSize',w.DWORD),('cntUsage',w.DWORD),('pid',w.DWORD),
                  ('heap',size),('module',w.DWORD),('threads',w.DWORD),
                  ('parent',w.DWORD),('priority',w.LONG),('flags',w.DWORD),('exe',w.WCHAR*260)]
    class Counters(ctypes.Structure):
        _fields_=[('cb',w.DWORD),('faults',w.DWORD),*[(name,size) for name in
                  ('peak_working_set','working_set','peak_paged','paged','peak_nonpaged',
                   'nonpaged','pagefile','peak_pagefile','private_commit')]]
    kernel.CreateToolhelp32Snapshot.argtypes=[w.DWORD,w.DWORD];kernel.CreateToolhelp32Snapshot.restype=w.HANDLE
    kernel.Process32FirstW.argtypes=[w.HANDLE,ctypes.POINTER(Entry)];kernel.Process32FirstW.restype=w.BOOL
    kernel.Process32NextW.argtypes=[w.HANDLE,ctypes.POINTER(Entry)];kernel.Process32NextW.restype=w.BOOL
    kernel.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];kernel.OpenProcess.restype=w.HANDLE
    kernel.CloseHandle.argtypes=[w.HANDLE];kernel.CloseHandle.restype=w.BOOL
    psapi.GetProcessMemoryInfo.argtypes=[w.HANDLE,ctypes.POINTER(Counters),w.DWORD];psapi.GetProcessMemoryInfo.restype=w.BOOL
    snapshot=kernel.CreateToolhelp32Snapshot(2,0)
    if snapshot==ctypes.c_void_p(-1).value:raise ctypes.WinError(ctypes.get_last_error())
    parents={}
    try:
        entry=Entry();entry.dwSize=ctypes.sizeof(entry)
        if not kernel.Process32FirstW(snapshot,ctypes.byref(entry)):raise ctypes.WinError(ctypes.get_last_error())
        while True:
            parents[int(entry.pid)]=int(entry.parent)
            if not kernel.Process32NextW(snapshot,ctypes.byref(entry)):
                code=ctypes.get_last_error()
                if code!=18:raise ctypes.WinError(code)  # ERROR_NO_MORE_FILES
                break
    finally:kernel.CloseHandle(snapshot)
    selected={int(root_pid)} if root_pid in parents else set()
    while True:
        expanded=selected|{pid for pid,parent in parents.items() if parent in selected}
        if expanded==selected:break
        selected=expanded
    rows=[];errors=[]
    if not selected:errors.append('Owned root absent from process snapshot')
    for pid in sorted(selected):
        handle=kernel.OpenProcess(0x0400|0x0010,False,pid)
        if not handle:
            errors.append('OpenProcess '+str(pid)+': '+str(ctypes.get_last_error()));continue
        try:
            counters=Counters();counters.cb=ctypes.sizeof(counters)
            if not psapi.GetProcessMemoryInfo(handle,ctypes.byref(counters),counters.cb):
                errors.append('GetProcessMemoryInfo '+str(pid)+': '+str(ctypes.get_last_error()));continue
            rows.append({'pid':pid,'parent_pid':parents[pid],'working_set_bytes':int(counters.working_set),
                         'private_commit_bytes':int(counters.private_commit)})
        finally:kernel.CloseHandle(handle)
    return {'supported':True,'complete':not errors,'processes':rows,'errors':errors,
            'working_set_sum_bytes':sum(r['working_set_bytes'] for r in rows),
            'private_commit_sum_bytes':sum(r['private_commit_bytes'] for r in rows)}


class MemoryRecorder:
    def __init__(self,folder,pid):
        self.file=Path(folder)/'resource_samples.jsonl';self.pid=pid
        self.samples=0;self.incomplete=0;self.errors=[];self.peak_rss=0;self.peak_private=0

    def sample(self,elapsed,host_fraction):
        try:
            row=process_tree_memory(self.pid)
            row.update(elapsed_seconds=elapsed,host_memory_fraction=host_fraction)
            with self.file.open('a',encoding='utf-8') as stream:stream.write(json.dumps(row)+'\n')
            self.samples+=1;self.incomplete+=not row.get('complete',False)
            self.peak_rss=max(self.peak_rss,row.get('working_set_sum_bytes',0))
            self.peak_private=max(self.peak_private,row.get('private_commit_sum_bytes',0))
        except Exception as error:
            self.incomplete+=1
            message=type(error).__name__+': '+str(error)
            if message not in self.errors:self.errors.append(message)

    def summary(self):
        return {'samples_saved':self.samples,'incomplete_or_failed_samples':self.incomplete,
                'peak_tree_working_set_sum_bytes':self.peak_rss if self.samples else None,
                'peak_tree_private_commit_sum_bytes':self.peak_private if self.samples else None,
                'sampler_errors':self.errors,'samples_file':self.file.name,
                'scope':'Read-only owned process tree; RSS sums can double count shared pages; private commit is not physical RAM'}
