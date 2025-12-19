The assignment requires building a standalone Python script (not a web server) that connects to Gmail using the official Gmail API with OAuth, fetches emails from the Inbox, stores them in a relational database, and then processes those emails based on rule-based conditions defined in a JSON file. These rules can check fields like From, Subject, Message, and Received Date, using predicates such as contains, equals, does not contain, or date comparisons (less/greater than). Each rule also has actions like mark as read, mark as unread, or move message to a Gmail label.

**What the Candidate Must Do:**
The candidate should:
-Authenticate with Gmail API (using OAuth) and fetch emails.
-Save the fetched emails into a relational database (Postgres/MySQL/SQLite).
-Load rule definitions from a JSON file and evaluate each email in Python.
-Apply the required actions through the Gmail REST API (mark read/unread, move email).
-Provide a GitHub repo with all code, a README explaining installation and usage, and ideally include test cases.