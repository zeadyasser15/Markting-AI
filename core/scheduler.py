import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.date import DateTrigger

from storage.database import (
    get_scheduled_campaigns,
    update_campaign_status,
    get_campaign_statistics
)

TIMEZONE = ZoneInfo("Africa/Cairo")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def activate_campaign(campaign_id):
    try:
        stats = get_campaign_statistics(campaign_id)

        if not stats:
            logger.warning("Campaign %s not found.", campaign_id)
            return False

        if stats["status"] != "Draft":
            return stats["status"] == "Active"

        updated = update_campaign_status(campaign_id, "Active")

        if updated:
            logger.info(
                "Campaign %s activated successfully.",
                campaign_id
            )
            return True

        return False

    except ValueError as error:
        logger.warning(
            "Campaign %s activation pending: %s",
            campaign_id,
            error
        )
        return False


def complete_campaign(campaign_id):
    try:
        stats = get_campaign_statistics(campaign_id)

        if not stats:
            logger.warning("Campaign %s not found.", campaign_id)
            return

        if stats["status"] != "Active":
            logger.info(
                "Campaign %s skipped: current status is %s.",
                campaign_id,
                stats["status"]
            )
            return

        updated = update_campaign_status(
            campaign_id,
            "Completed"
        )

        if updated:
            logger.info(
                "Campaign %s completed successfully.",
                campaign_id
            )

    except ValueError as error:
        logger.error(
            "Campaign %s completion failed: %s",
            campaign_id,
            error
        )


def remove_job_if_exists(scheduler, job_id):
    if scheduler.get_job(job_id):
        scheduler.remove_job(job_id)
        logger.info("Removed job: %s", job_id)


def remove_campaign_jobs(scheduler, campaign_id):
    remove_job_if_exists(
        scheduler,
        f"campaign_start_{campaign_id}"
    )

    remove_job_if_exists(
        scheduler,
        f"campaign_end_{campaign_id}"
    )


def schedule_job_if_changed(
    scheduler,
    func,
    run_at,
    args,
    job_id
):
    existing_job = scheduler.get_job(job_id)

    if existing_job:
        current_run = existing_job.next_run_time

        if current_run == run_at:
            return

    scheduler.add_job(
        func,
        trigger=DateTrigger(
            run_date=run_at,
            timezone=TIMEZONE
        ),
        args=args,
        id=job_id,
        replace_existing=True
    )

    logger.info("Scheduled job: %s at %s", job_id, run_at)


def sync_campaign_jobs(scheduler):
    campaigns = get_scheduled_campaigns()
    now = datetime.now(TIMEZONE)

    known_campaign_ids = set()

    for campaign in campaigns:
        (
            campaign_id,
            start_date,
            start_time,
            end_date,
            end_time,
            status
        ) = campaign

        known_campaign_ids.add(campaign_id)

        has_schedule = all((
            start_date,
            start_time,
            end_date,
            end_time
        ))

        if status not in ("Draft", "Active") or not has_schedule:
            remove_campaign_jobs(scheduler, campaign_id)
            continue

        try:
            start_at = datetime.strptime(
                f"{start_date} {start_time}",
                "%Y-%m-%d %H:%M"
            ).replace(tzinfo=TIMEZONE)

            end_at = datetime.strptime(
                f"{end_date} {end_time}",
                "%Y-%m-%d %H:%M"
            ).replace(tzinfo=TIMEZONE)

        except ValueError:
            logger.error(
                "Campaign %s has invalid schedule values.",
                campaign_id
            )
            remove_campaign_jobs(scheduler, campaign_id)
            continue

        if end_at <= now:
            remove_campaign_jobs(scheduler, campaign_id)

            if status == "Active":
                complete_campaign(campaign_id)

            continue

        start_job_id = f"campaign_start_{campaign_id}"
        end_job_id = f"campaign_end_{campaign_id}"

        if status == "Draft":
            remove_job_if_exists(scheduler, end_job_id)

            if start_at <= now:
                remove_job_if_exists(scheduler, start_job_id)
                activate_campaign(campaign_id)
            else:
                schedule_job_if_changed(
                    scheduler,
                    activate_campaign,
                    start_at,
                    [campaign_id],
                    start_job_id
                )

        elif status == "Active":
            remove_job_if_exists(scheduler, start_job_id)

            schedule_job_if_changed(
                scheduler,
                complete_campaign,
                end_at,
                [campaign_id],
                end_job_id
            )

    # Remove jobs belonging to campaigns deleted from the database.
    for job in scheduler.get_jobs():
        if job.id.startswith(("campaign_start_", "campaign_end_")):
            try:
                campaign_id = int(job.id.rsplit("_", 1)[1])
            except ValueError:
                continue

            if campaign_id not in known_campaign_ids:
                remove_job_if_exists(scheduler, job.id)

    logger.info(
        "Campaign synchronization completed. Loaded %s campaigns.",
        len(known_campaign_ids)
    )


def start_scheduler():
    scheduler = BlockingScheduler(timezone=TIMEZONE)

    sync_campaign_jobs(scheduler)

    scheduler.add_job(
        sync_campaign_jobs,
        trigger="interval",
        seconds=30,
        args=[scheduler],
        id="campaign_sync",
        replace_existing=True
    )

    logger.info("Dynamic Campaign Scheduler started.")

    scheduler.start()
