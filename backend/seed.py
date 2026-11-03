"""CLI commands: bootstrap seeding and maintenance helpers."""

from datetime import timedelta

import click
from flask import current_app

from extensions import db
from models import ROLE_ADMIN, User, VehicleCountReport, VehicleEvent
from services import auth_service, camera_service, image_service, user_service
from utils import utcnow


def seed_admin():
    """Create the first administrator when the user table is empty.

    Requires ADMIN_PASSWORD; fails fast (non-zero exit) when missing so a
    misconfigured deployment cannot silently boot without a way to sign in.
    """
    if User.query.count() > 0:
        click.echo("Users already exist; skipping bootstrap administrator.")
        return None

    username = (current_app.config.get("ADMIN_USERNAME") or "admin").strip()
    password = current_app.config.get("ADMIN_PASSWORD") or ""
    display_name = (current_app.config.get("ADMIN_DISPLAY_NAME") or "Administrator").strip()

    if not user_service.USERNAME_PATTERN.match(username):
        click.echo(
            f"ERROR: ADMIN_USERNAME '{username}' is invalid (3-64 chars: letters, "
            "digits, dots, dashes or underscores).",
            err=True,
        )
        raise SystemExit(1)

    if not password:
        click.echo(
            "ERROR: ADMIN_PASSWORD is required to create the initial administrator. "
            "Set it in your .env file and restart.",
            err=True,
        )
        raise SystemExit(1)

    if len(password) < user_service.MIN_PASSWORD_LENGTH:
        click.echo(
            f"ERROR: ADMIN_PASSWORD must be at least "
            f"{user_service.MIN_PASSWORD_LENGTH} characters.",
            err=True,
        )
        raise SystemExit(1)

    admin = User(
        username=username,
        display_name=display_name or username,
        role=ROLE_ADMIN,
        is_active=True,
    )
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    click.echo(f"Created initial administrator '{username}'.")
    return admin


def register_cli(app):
    @app.cli.command("init-app")
    def init_app_command():
        """Idempotent bootstrap: seed the first admin and sync cameras from env."""
        seed_admin()

        created, updated, deactivated = camera_service.sync_cameras(
            app.config.get("CAMERAS", [])
        )
        click.echo(
            f"Camera sync complete: {created} created, {updated} updated, "
            f"{deactivated} deactivated."
        )

    @app.cli.command("set-user-password")
    @click.argument("username")
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def set_user_password(username, password):
        """Reset a user's password (maintenance / lockout recovery)."""
        user = (
            User.query.filter(db.func.lower(User.username) == username.strip().lower())
            .first()
        )
        if user is None:
            click.echo(f"ERROR: user '{username}' not found.", err=True)
            raise SystemExit(1)

        if len(password or "") < user_service.MIN_PASSWORD_LENGTH:
            click.echo(
                f"ERROR: password must be at least "
                f"{user_service.MIN_PASSWORD_LENGTH} characters.",
                err=True,
            )
            raise SystemExit(1)

        user.set_password(password)
        user.failed_login_attempts = 0
        user.locked_until = None
        auth_service.revoke_all_user_tokens(user.id)
        db.session.commit()
        click.echo(f"Password updated for '{user.username}'. Active sessions revoked.")

    @app.cli.command("prune-events")
    @click.option("--days", type=int, required=True, help="Delete data received more than N days ago.")
    @click.option("--dry-run", is_flag=True, help="Only report what would be deleted.")
    def prune_events(days, dry_run):
        """Retention: delete old LPR events and counting reports (+ snapshots).

        Example crontab entry (daily at 03:30, keep 90 days):

            30 3 * * * docker compose exec -T backend \\
                flask --app wsgi prune-events --days 90
        """
        if days < 1:
            click.echo("ERROR: --days must be >= 1.", err=True)
            raise SystemExit(1)

        cutoff = utcnow() - timedelta(days=days)
        event_query = VehicleEvent.query.filter(VehicleEvent.received_at < cutoff)
        report_query = VehicleCountReport.query.filter(
            VehicleCountReport.received_at < cutoff
        )

        if dry_run:
            click.echo(
                f"Would delete {event_query.count()} event(s) and "
                f"{report_query.count()} counting report(s) received before "
                f"{cutoff.isoformat(timespec='seconds')}Z."
            )
            return

        deleted_events = 0
        deleted_reports = 0
        images_removed = 0

        while True:
            batch = event_query.order_by(VehicleEvent.id.asc()).limit(500).all()
            if not batch:
                break

            paths = []
            for event in batch:
                paths.extend(
                    path for path in (event.plate_image_path, event.full_image_path) if path
                )
                db.session.delete(event)

            db.session.commit()
            image_service.delete_snapshots(paths)
            deleted_events += len(batch)
            images_removed += len(paths)

        while True:
            batch = report_query.order_by(VehicleCountReport.id.asc()).limit(500).all()
            if not batch:
                break

            paths = [report.snapshot_path for report in batch if report.snapshot_path]
            for report in batch:
                db.session.delete(report)

            db.session.commit()
            image_service.delete_snapshots(paths)
            deleted_reports += len(batch)
            images_removed += len(paths)

        click.echo(
            f"Retention complete: {deleted_events} event(s), {deleted_reports} "
            f"counting report(s) and {images_removed} snapshot file(s) deleted "
            f"(cutoff {cutoff.isoformat(timespec='seconds')}Z)."
        )

    @app.cli.command("prune-junk-events")
    @click.option("--dry-run", is_flag=True, help="Only report what would be deleted.")
    def prune_junk_events(dry_run):
        """Delete detection rows created from miscounted ingest payloads.

        Before the counting-ingest fix, the camera's flat real-time counting
        samples were stored as detection events. Those rows carry no plate, no
        vehicle type and no snapshot, so they are safe to remove. Run with
        --dry-run first.
        """
        junk = VehicleEvent.query.filter(
            VehicleEvent.plate.is_(None),
            VehicleEvent.vehicle_type.is_(None),
            VehicleEvent.plate_image_path.is_(None),
            VehicleEvent.full_image_path.is_(None),
        )

        total = junk.count()
        if dry_run:
            click.echo(f"Would delete {total} junk event(s).")
            return

        deleted = 0
        while True:
            batch = junk.order_by(VehicleEvent.id.asc()).limit(500).all()
            if not batch:
                break
            for event in batch:
                db.session.delete(event)
            db.session.commit()
            deleted += len(batch)

        click.echo(f"Deleted {deleted} junk event(s).")
