"""Run a single engine tool with bounded lifetime, logs and an owned process tree."""
import os
import re
import signal
import subprocess
import sys
import time


def windows_job():
    """Closing this handle terminates only processes assigned to our private job."""
    import ctypes as c
    from ctypes import wintypes as w

    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = w.HANDLE
    kernel.SetInformationJobObject.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD]
    kernel.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    kernel.CloseHandle.argtypes = [w.HANDLE]
    job = kernel.CreateJobObjectW(None, None)
    if not job:
        raise c.WinError(c.get_last_error())
    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION. Two LARGE_INTEGERs precede LimitFlags.
    size = 144 if c.sizeof(c.c_void_p) == 8 else 112
    limits = c.create_string_buffer(size)
    w.DWORD.from_buffer(limits, 16).value = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel.SetInformationJobObject(job, 9, limits, size):
        error = c.get_last_error()
        kernel.CloseHandle(job)
        raise c.WinError(error)

    def assign(proc):
        if not kernel.AssignProcessToJobObject(job, int(proc._handle)):
            raise c.WinError(c.get_last_error())

    return assign, lambda: kernel.CloseHandle(job)


def first_error(log):
    with log.open(encoding="utf-8-sig", errors="replace") as stream:
        for line in stream:
            if re.search(r"(?i)conflicting instance|(?:fatal )?error(?:\s+[A-Z]+\d+)?\s*:|^Result: Failed", line):
                return line.strip()[:350] + ". "
    return ""


def execute(command, cwd, log, timeout):
    """Gate child creation until ownership is established, even for batch files."""
    if str(command[0]).casefold().endswith((".cmd", ".bat")) and any(
            re.search(r'[%!&|<>"^\r\n()]', str(arg)) for arg in command):
        raise ValueError("Unsafe batch command arguments.")
    deadline = time.monotonic() + timeout
    windows = os.name == "nt"
    with log.open("xb") as output:
        child = None
        if windows:
            assign, close = windows_job()
        try:
            if windows:
                gate = ("import subprocess,sys;sys.exit(subprocess.call(sys.argv[1:],stdin=subprocess.DEVNULL)"
                        " if sys.stdin.buffer.read(1)==b'1' else 1)")
                child = subprocess.Popen([sys.executable, "-I", "-B", "-c", gate, *command],
                                         cwd=cwd, stdin=subprocess.PIPE, stdout=output,
                                         stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
                assign(child)
                child.stdin.write(b"1")
                child.stdin.close()
            else:
                child = subprocess.Popen(command, cwd=cwd, start_new_session=True, stdin=subprocess.DEVNULL,
                                         stdout=output, stderr=subprocess.STDOUT)
            code = child.wait(timeout=max(0, deadline-time.monotonic()))
            if code:
                raise ValueError(f"{first_error(log)}{command[0]} exit {code}. Inspect {log}")
        except subprocess.TimeoutExpired:
            raise ValueError(f"Engine tool timeout. Inspect {log}") from None
        finally:
            if windows:
                close()
            elif child is not None:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            if child is not None:
                if child.stdin:
                    child.stdin.close()
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=15)
