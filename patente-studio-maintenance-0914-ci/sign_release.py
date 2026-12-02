import ipaddress
from urllib.parse import urlsplit
STABLE_0913_SHA256 = '75fdf94f5f7047bb2d5794b1a1bf77069f5a3a39b7a0fcca6a80ccb3693b98a1'

REQUIRED_0914_CHECKS = frozenset({
    'original_0913_capture_and_qr',
    'actual_signed_in_app_update_and_edge_restart',
    'configuration_archive_images_and_legacy_tablet_pin_preserved',
    'previous_executable_preserved_no_duplicate_update',
    'production_editor_save_after_update',
    'duplicate_instance_prevented',
    'reopen_after_forced_exit',
    'archive_integrity_full_jpeg_decode',
    'actual_edge_desktop_route',
    'offline_ai_inference_independent_photos',
    'update_progress_overlay_visible_on_navigation',
    'automatic_document_backup_and_non_destructive_restore',
    'actual_windows_failed_start_rollback',
    'actual_windows_smb_migration_and_cross_profile_retry',
    'actual_windows_smb_exclusive_lock_disconnect_and_reconnect',
    'windows_smb_single_receipt_and_separate_verified_backup',
    'actual_windows_pending_pair_recovery_after_restart',
    'actual_windows_sealed_daily_copy_and_restore',
    'actual_windows_sealed_missing_or_changed_key_rejected',
})


MAX_EXE_BYTES = 64 * 1024 * 1024


def read_candidate(path):
    # The SAME bytes are used for the Windows report, build metadata and signature.
    # Do not read the path again after validating the report.
    with path.open('rb') as f:
        data = f.read(MAX_EXE_BYTES + 1)
    if len(data) < 100000 or len(data) > MAX_EXE_BYTES or not data.startswith(b'MZ'):
        raise ValueError('Not a Windows EXE under 64MB')
    return data


def validate_url(raw, filename, loopback_test=False):
    if any(ord(c) < 32 or ord(c) == 127 for c in raw):
        raise ValueError('Invalid download URL control character')
    u = urlsplit(raw)
    if not u.hostname or u.username is not None or u.password is not None or u.fragment:
        raise ValueError('Invalid download URL')
    if loopback_test:
        if (u.scheme != 'http' or u.netloc != '127.0.0.1:19099'
                or u.path != '/' + filename or u.query):
            raise ValueError('Test manifest restricted to http://127.0.0.1:19099/<EXE filename>')
    else:
        host=u.hostname.rstrip('.').lower()
        try: loopback=ipaddress.ip_address(host).is_loopback
        except ValueError: loopback=host == 'localhost' or host.endswith('.localhost')
        if u.scheme != 'https' or loopback:
            raise ValueError('Production download URL must be non-loopback HTTPS')


