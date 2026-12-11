"""
What an external timer tick should do right now (Taiwan time). Standard library only.

The external timer (cron-job.org) dispatches the workflow with job=tick every 10 minutes,
because GitHub drops many of its own scheduled runs. A tick never forces work: results still
go through gate.py, so outside a game window the run stops after a few seconds.

  python tick.py  -> prints "name=<job>" and "catchup=0|1" lines for $GITHUB_OUTPUT
"""
import datetime as dt

TZ = dt.timezone(dt.timedelta(hours=8))


def decide(now):
    """Return (job, catchup) for a tick at Taiwan time `now`."""
    hm = now.hour * 60 + now.minute
    if now.weekday() in (0, 3) and 9 * 60 + 10 <= hm < 9 * 60 + 20:
        return "stories", False                      # Mon + Thu 09:10–09:19
    if now.weekday() == 0 and 10 * 60 <= hm < 10 * 60 + 10:
        return "radar", False                        # Mon 10:00–10:09: weekly event radar
    if 21 * 60 <= hm < 21 * 60 + 10:
        return "remind", False                       # daily 21:00–21:09: remind about approved events today
    if hm in range(8 * 60 + 40, 8 * 60 + 50) or hm in range(12 * 60 + 40, 12 * 60 + 50):
        return "results", True                       # morning / noon catch-up
    return "results", False


if __name__ == "__main__":
    job, catchup = decide(dt.datetime.now(TZ))
    print(f"name={job}")
    print(f"catchup={int(catchup)}")
