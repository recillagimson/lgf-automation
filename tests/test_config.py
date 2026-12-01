"""Settings load tokens from secrets/.env, not only the root .env."""
from pathlib import Path

from app.config import Settings


def test_settings_env_files_include_gitignored_secrets_env():
    files = Settings.model_config["env_file"]
    paths = [Path(f) for f in files]
    assert any(p.name == ".env" and p.parent.name != "secrets" for p in paths)
    assert any(p.name == ".env" and p.parent.name == "secrets" for p in paths)


def test_approvals_columns_match_apps_layout_with_affiliate_name():
    """APPS gained Affiliate Name (F), so Bank onward sits one column right."""
    from app.services.approvals import DEFAULT_COLS

    fields = Settings.model_fields
    assert fields["approvals_range"].default == "A1:M"
    assert fields["approvals_cols"].default == "1,4,7,9,11,12"  # B,E,H,J,L,M
    cols = dict(zip(
        ("date_approved", "client", "bank", "amount", "invoice_sent", "rep"),
        map(int, fields["approvals_cols"].default.split(",")),
    ))
    assert {k: DEFAULT_COLS[k] for k in cols} == cols
