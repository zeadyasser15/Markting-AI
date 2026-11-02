from datetime import datetime
from unittest.mock import patch, MagicMock
from zoneinfo import ZoneInfo

from core.scheduler import (
    activate_campaign,
    complete_campaign,
    sync_campaign_jobs
)


def test_activate_campaign():
    with patch(
        "core.scheduler.update_campaign_status",
        return_value=True
    ) as mock_update:
        assert activate_campaign(4) is True
        mock_update.assert_called_once_with(4, "Active")


def test_activation_rejected():
    with patch(
        "core.scheduler.update_campaign_status",
        side_effect=ValueError("Posts not approved")
    ):
        assert activate_campaign(4) is False


def test_complete_active_campaign():
    with patch(
        "core.scheduler.get_campaign_statistics",
        return_value={"status": "Active"}
    ), patch(
        "core.scheduler.update_campaign_status",
        return_value=True
    ) as mock_update:
        complete_campaign(4)
        mock_update.assert_called_once_with(4, "Completed")


def test_paused_campaign_not_completed():
    with patch(
        "core.scheduler.get_campaign_statistics",
        return_value={"status": "Paused"}
    ), patch(
        "core.scheduler.update_campaign_status"
    ) as mock_update:
        complete_campaign(4)
        mock_update.assert_not_called()


def test_missing_schedule_removes_jobs():
    scheduler = MagicMock()
    scheduler.get_jobs.return_value = []

    scheduler.get_job.return_value = object()

    campaign = (
        10, None, None, None, None, "Draft"
    )

    with patch(
        "core.scheduler.get_scheduled_campaigns",
        return_value=[campaign]
    ):
        sync_campaign_jobs(scheduler)

    scheduler.remove_job.assert_any_call("campaign_start_10")
    scheduler.remove_job.assert_any_call("campaign_end_10")


def test_deleted_campaign_removes_orphan_jobs():
    scheduler = MagicMock()

    orphan_start = MagicMock()
    orphan_start.id = "campaign_start_99"

    orphan_end = MagicMock()
    orphan_end.id = "campaign_end_99"

    scheduler.get_jobs.return_value = [
        orphan_start,
        orphan_end
    ]

    with patch(
        "core.scheduler.get_scheduled_campaigns",
        return_value=[]
    ):
        sync_campaign_jobs(scheduler)

    scheduler.remove_job.assert_any_call("campaign_start_99")
    scheduler.remove_job.assert_any_call("campaign_end_99")
