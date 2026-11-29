"""Small lifecycle helpers for partially initialized hardware drivers."""
from contextlib import contextmanager
from functools import wraps
import logging


def close_attributes(owner, *names):
    """Detach first, then try every close even when one device has disappeared."""
    for name in names:
        resource = getattr(owner, name, None)
        setattr(owner, name, None)
        if resource is not None:
            try:
                resource.close()
            except Exception:
                logging.getLogger(__name__).exception('Closing %s failed', name)


def cleanup_on_failure(method):
    """Close failed constructors and false/exceptional initialize() results."""
    @wraps(method)
    def wrapped(self, *args, **kwargs):
        success = False
        try:
            result = method(self, *args, **kwargs)
            success = result is not False
            return result
        finally:
            if not success:
                self.close()
    return wrapped


def zero2w_gpio():
    """Load the board binding only when a driver needs a physical GPIO line."""
    try:
        import wiringpi_zero2w
    except ImportError as exc:
        raise RuntimeError("GPIO requires the wiringpi-zero2w binding") from exc
    return wiringpi_zero2w


def stop_process(process):
    """Reap a child on timeout, error or Ctrl+C; do not leave it running."""
    import subprocess
    try:
        if process.poll() is None:
            process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
    finally:
        for pipe in (process.stdout, process.stderr):
            if pipe is not None:
                pipe.close()


@contextmanager
def sdr_stream(device, direction, sample_format):
    """Close a SoapySDR stream on read/activation errors and cancellation."""
    stream = device.setupStream(direction, sample_format)
    try:
        result = device.activateStream(stream)
        if isinstance(result, int) and result < 0:
            raise RuntimeError(f'SDR stream activation failed: {result}')
        yield stream
    finally:
        try:
            device.deactivateStream(stream)
        except Exception:
            logging.getLogger(__name__).exception('SDR stream deactivation failed')
        try:
            device.closeStream(stream)
        except Exception:
            logging.getLogger(__name__).exception('SDR stream close failed')
