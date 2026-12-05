"""Public company job boards we read (build step 4b). Only India-located jobs are kept.

To add a company: find its board token in the careers URL
(job-boards.greenhouse.io/<token>, jobs.lever.co/<token>, jobs.ashbyhq.com/<token>,
jobs.smartrecruiters.com/<token>) and add a line. Workday sites also need an entry in WORKDAY_SITES.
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
    ("smartrecruiters", "BoschGroup", "Bosch"),
    ("smartrecruiters", "Swiggy", "Swiggy"),
    ("smartrecruiters", "Experian", "Experian"),
    ("smartrecruiters", "Freshworks", "Freshworks"),
    ("smartrecruiters", "WesternDigital", "Western Digital"),
    ("workday", "salesforce", "Salesforce"),
]

# Workday careers sites: token -> (host, site), from the careers URL
# https://<host>/en-US/<site>. Workday rate-limits hard: add sites one at a time and check them.
WORKDAY_SITES: dict[str, tuple[str, str]] = {
    "salesforce": ("salesforce.wd12.myworkdayjobs.com", "External_Career_Site"),
}
