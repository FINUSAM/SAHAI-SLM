# scheduler

Turns saved times into notifications. Outside the core, like speech-to-text: the pipeline hands
it times after the user approves, and it knows nothing about GTD.

| File | What it is |
| --- | --- |
| `interface.py` | The `Scheduler` protocol and the four kinds: remind, follow_up, due, start |
| `fake.py` | The stand-in: remembers what it was asked to schedule |
| `log_scheduler.py` | The prototype's scheduler (`scheduler: log`): appends each request to a JSON Lines file and reads back what is still pending. The test page shows a browser notification when a time comes |

The app uses Android local notifications.
