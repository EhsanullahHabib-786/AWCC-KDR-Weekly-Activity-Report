"""Central settings for the AWCC KDR Power Department app."""

APP_NAME = "AWCC Power App"
DEFAULT_PREPARER = "Engineer Ehsanullah Habib"
REPORT_TITLE = "Operation Department (Kandahar Power Team Weekly report)"

FONT_NAME = "Times New Roman"
BODY_PT = 12
HEADING_PT = 14

LOGO_RELATIVE_PATH = "assets/awcc_logo.png"   # loaded dynamically, swap the PNG any time

# region code -> label (Boldak = Spinboldak; it shares the Kandahar tab)
REGIONS = [("KDR", "Kandahar"), ("BLD", "Boldak"), ("ZBL", "Zabul"),
           ("UZN", "Urozgan"), ("HLD", "Helmand")]
REGION_LABEL = dict(REGIONS)
# Summary table / Top Accomplishments group Boldak under KDR
SUMMARY_GROUP = {"KDR": "KDR", "BLD": "KDR", "ZBL": "ZBL", "UZN": "UZN", "HLD": "HLD"}
SUMMARY_ORDER = ["KDR", "UZN", "ZBL", "HLD"]
CHART_LABELS = [("KDR", "KDR/Kandahar"), ("BLD", "Boldak"), ("ZBL", "Zabul"),
                ("UZN", "Urozgan"), ("HLD", "Helmand")]

PROVINCES = ["KDR", "UZN", "HLD", "ZBL", "BS"]       # BS = Brand Shops (shown in every tab)
PROVINCE_PREFIXES = ["KDR", "UZN", "HLD", "ZBL", "BS"]

ACTIVITY_TYPES = ["Checkup", "A Service", "Installation", "Troubleshooting",
                  "Refueling", "Workshop", "Other"]
COUNT_ONLY_TYPES = ("A Service",)          # never listed individually in reports
CATEGORIES = ["Mechanical", "Electrical", "Air-conditions"]
ROLES = ["DG Mechanic", "Electrician", "AC Technician", "Plumber", "Welder", "Other"]
CONDITIONS = ["New", "Old dismantled", "Repaired"]
DIRECTIONS = ["Installed", "Dismantled to store"]
SHIFTS_NORMAL = ["Day", "Night"]
SHIFTS_RAMADAN = ["Day", "Afternoon", "Night"]
DATE_FMT = "%d-%b-%Y"

SECTIONS = {"top_issue": "Top Issues", "crq": "Completed CRQs",
            "key_target": "Key Target for the coming Weeks",
            "project": "Ongoing power projects"}
