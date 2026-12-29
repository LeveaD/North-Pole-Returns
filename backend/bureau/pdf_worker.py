"""One isolated, size-limited text PDF parse. Invoked by documents.py only."""
import json
import sys

MEMORY = 512 * 1024 * 1024


def limit_memory() -> None:
    if sys.platform != "win32":
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
        return

    import ctypes as c
    from ctypes import wintypes as w

    class BasicLimits(c.Structure):
        _fields_ = [
            ("process_time", c.c_longlong), ("job_time", c.c_longlong),
            ("flags", w.DWORD), ("min_ws", c.c_size_t), ("max_ws", c.c_size_t),
            ("processes", w.DWORD), ("affinity", c.c_size_t),
            ("priority", w.DWORD), ("scheduling", w.DWORD),
        ]

    class Limits(c.Structure):
        _fields_ = [("basic", BasicLimits), ("io", c.c_ulonglong * 6),
                    ("process_memory", c.c_size_t), ("remaining", c.c_size_t * 3)]

    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = w.HANDLE
    job = w.HANDLE(kernel.CreateJobObjectW(None, None))
    limits = Limits()
    limits.basic.flags = 0x100  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
    limits.process_memory = MEMORY
    # Keep the job handle open for the entire lifetime of this worker.
    if (not job or not kernel.SetInformationJobObject(job, 9, c.byref(limits), c.sizeof(limits))
            or not kernel.AssignProcessToJobObject(job, w.HANDLE(-1))):
        raise RuntimeError("Cannot constrain parser")


def main() -> None:
    limit_memory()
    import pymupdf

    data = sys.stdin.buffer.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise ValueError
    with pymupdf.open(stream=data, filetype="pdf") as doc:  # type: ignore[no-untyped-call]
        if (not doc.is_pdf or doc.needs_pass or doc.is_repaired or not 1 <= len(doc) <= 10
                or doc.xref_get_key(-1, "Encrypt")[0] != "null"):
            raise ValueError
        remaining = 40_000
        pages: list[str] = []
        for page in doc:
            text = page.get_text("text")
            remaining -= len(text)
            if remaining < 0 or not text.strip() or "\ufffd" in text:
                raise ValueError
            pages.append(text)
    sys.stdout.buffer.write(json.dumps(pages).encode("ascii"))


if __name__ == "__main__":
    main()
