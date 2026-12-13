# web

The capture and review page, served by the API at `/`. Plain HTML, CSS and JavaScript: no
framework and no build step. The Flutter review screen replaces it.

| File | What it is |
| --- | --- |
| `index.html` | The page: the text box and mic, the review, and the side panels |
| `app.js` | Capture, answer rounds, the review (tick, edit type, title, parent, dates, people), save, the capture log, the tree, notifications |
| `speech.js` | The mic, on the device only: the browser's speech recognition with `processLocally`. Where the browser cannot recognise speech locally, the mic stays off |
| `style.css` | Styles |

What the page follows from the spec: nothing is saved until "Save"; stated items start ticked;
suggested items, new domains and new people start unticked. The page sends the browser's own
time zone and moment with each capture, so "tomorrow" is the user's tomorrow.

Notifications: the log scheduler only records times. The page asks `/scheduled` every 30
seconds and shows a browser notification, once, for each time that has come, if notifications
are turned on.
