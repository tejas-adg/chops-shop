"""Source timestamps displayed consistently on the dashboard."""
from datetime import datetime
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")

def updated(epoch):
    try:
        if float(epoch) > 0:
            return "Updated " + datetime.fromtimestamp(float(epoch),PACIFIC).strftime("%m/%d %H:%M PT")
    except (OverflowError,OSError,TypeError,ValueError):
        pass
    return "Update time unavailable"
