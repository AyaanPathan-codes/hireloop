"""Public company job boards we read (build step 4b). Only India-located jobs are kept.

To add a company: find its board token in the careers URL
(job-boards.greenhouse.io/<token>, jobs.lever.co/<token>, jobs.ashbyhq.com/<token>) and add a line.
Checked 2026-12-05: every board below listed India jobs.
"""

BOARDS: list[tuple[str, str, str]] = [  # (platform, token, company name)
    ("lever", "paytm", "Paytm"),
    ("lever", "meesho", "Meesho"),
    ("lever", "zeta", "Zeta"),
    ("lever", "cred", "CRED"),
    ("ashby", "sarvam", "Sarvam AI"),
    ("ashby", "atlan", "Atlan"),
    ("greenhouse", "razorpaysoftwareprivatelimited", "Razorpay"),
    ("greenhouse", "groww", "Groww"),
    ("greenhouse", "highradius", "HighRadius"),
    ("greenhouse", "hackerrank", "HackerRank"),
    ("greenhouse", "druva", "Druva"),
    ("greenhouse", "okta", "Okta"),
    ("greenhouse", "mongodb", "MongoDB"),
    ("greenhouse", "databricks", "Databricks"),
    ("greenhouse", "stripe", "Stripe"),
    ("greenhouse", "rubrik", "Rubrik"),
    ("greenhouse", "gitlab", "GitLab"),
    ("greenhouse", "elastic", "Elastic"),
    ("greenhouse", "twilio", "Twilio"),
    ("greenhouse", "airbnb", "Airbnb"),
    ("greenhouse", "coinbase", "Coinbase"),
]
