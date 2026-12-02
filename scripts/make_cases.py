"""Build the 30 invented new-business submissions: the producer's email, the attachments and the answer key.

    python scripts/make_cases.py

Writes data/cases/<id>/email.txt, PDF attachments, and data/eval_cases.jsonl. Every business, person,
number and market is invented. The answer key says what a careful placement analyst would send, hold or ask for.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from intake.playbook import Playbook  # noqa: E402

OUT = ROOT / "data" / "cases"
C, M = "CONFLICT", "MISSING"

PRODUCERS = {
    "small_commercial": ("Dana Whitfield", "dana.whitfield@westline.example"),
    "middle_market": ("Marcus Lee", "marcus.lee@westline.example"),
    "cyber_pro": ("Priya Raman", "priya.raman@westline.example"),
}


def app(name, dba, street, city, state, zipc, desc, started, revenue, employees, eff, lines, prior, signed="11/20/2026", extra=None):
    rows = [("Applicant name", name), ("DBA", dba or ""), ("Mailing address", street), ("City, state, ZIP", f"{city}, {state} {zipc}"),
            ("Description of operations", desc), ("Year business started", started), ("Annual revenue (USD)", revenue),
            ("Full-time employees", employees), ("Proposed effective date", eff), ("Coverage requested", lines), ("Prior carrier", prior)]
    rows += extra or []
    rows.append(("Date signed", signed))
    return {"title": "Commercial Insurance Application", "rows": rows}


def wc(states):
    rows = [(f"Payroll, {s}", p) for s, p in states]
    return {"title": "Workers' Compensation Supplement", "rows": rows}


def sov(street, building, bpp, construction, year, sprinklered):
    return {"title": "Statement of Values", "rows": [("Location", street), ("Building value (USD)", building), ("Business personal property (USD)", bpp),
                                                    ("Construction", construction), ("Year built", year), ("Sprinklered", sprinklered)]}


def cyber(records, mfa_email, mfa_remote, backups="Weekly, offline"):
    return {"title": "Cyber Supplement", "rows": [("Records with personal information", records), ("MFA on email", mfa_email),
                                                  ("MFA on remote access", mfa_remote), ("Backups", backups)]}


def loss_runs(name, carrier):
    return {"title": "Loss Run Report", "rows": [("Insured", name), ("Carrier", carrier), ("Valued as of", "10/31/2026"),
                                                 ("Policy years", "2023-2024, 2024-2025, 2025-2026"), ("Claims", "None reported")]}


# Each case: id, team, title, email body, attachments {filename: form}, truth (field -> value, CONFLICT or MISSING), naics (accepted codes).
CASES = [
    dict(id="SC-01", team="small_commercial", title="Clean bakery, GL and BOP",
         email="Hi team,\n\nNew one for you. Lantern Bakery LLC in Tempe, a retail bakery and cafe open since 2014. They want general liability and a BOP effective January 1. Revenue was about $1.35M last year and they have 14 full-time staff. Application attached, contents are $180K.\n\nThanks,\nDana",
         files={"Lantern_Application.pdf": [app("Lantern Bakery LLC", "", "512 W University Dr", "Tempe", "AZ", "85281", "Retail bakery with seating; breads, pastries and coffee", "2014", "1,350,000", "14", "01/01/2027", "General liability; Businessowners policy", "Copperline Insurance", extra=[("Business personal property (USD)", "180,000")])]},
         truth=dict(insured_name="Lantern Bakery LLC", state="AZ", city="Tempe", revenue=1350000, employees=14, year_started=2014, effective_date="2027-01-01", lines=["gl", "bop"], bpp_value=180000),
         naics=["311811"]),
    dict(id="SC-02", team="small_commercial", title="Landscaper with payroll and loss runs",
         email="Hi team,\n\nOrtega Landscaping Inc. in Mesa needs GL and workers' comp for 2/1. Commercial and HOA landscape maintenance, started 2009. $2.8M in revenue, 22 employees, payroll is on the WC supplement. Three years of loss runs attached, clean.\n\nDana",
         files={"Ortega_App.pdf": [app("Ortega Landscaping Inc.", "", "2250 E Main St", "Mesa", "AZ", "85213", "Commercial and HOA landscape maintenance, irrigation repair", "2009", "2,800,000", "22", "02/01/2027", "General liability; Workers' compensation", "Desert State Mutual"), wc([("AZ", "1,050,000")])],
                "Ortega_Loss_Runs.pdf": [loss_runs("Ortega Landscaping Inc.", "Desert State Mutual")]},
         truth=dict(insured_name="Ortega Landscaping Inc.", state="AZ", city="Mesa", revenue=2800000, employees=22, payroll=1050000, year_started=2009, effective_date="2027-02-01", lines=["gl", "wc"], loss_runs=True),
         naics=["561730"]),
    dict(id="SC-03", team="small_commercial", title="Roofer, outside admitted appetite",
         email="Team,\n\nPike Street Roofing LLC, Tacoma WA. Residential and commercial re-roofing, in business since 2016, $3.9M revenue, 18 employees. Just GL for now, effective 1/15. App attached.\n\nDana",
         files={"PikeStreet_Application.pdf": [app("Pike Street Roofing LLC", "", "4410 S Pine St", "Tacoma", "WA", "98409", "Residential and commercial re-roofing and repairs", "2016", "3,900,000", "18", "01/15/2027", "General liability", "Cascade Casualty")]},
         truth=dict(insured_name="Pike Street Roofing LLC", state="WA", city="Tacoma", revenue=3900000, employees=18, year_started=2016, effective_date="2027-01-15", lines=["gl"]),
         naics=["238160"]),
    dict(id="SC-04", team="small_commercial", title="Dental office, revenue does not match",
         email="Hi all,\n\nCobalt Dental Group PLLC in Austin is moving their GL and BOP to us for 1/1. Three dentists, opened in 2018. The client told me revenue is about $3.4M this year. Signed app attached, BPP is on it.\n\nDana",
         files={"Cobalt_Dental_App.pdf": [app("Cobalt Dental Group PLLC", "", "9800 N Lamar Blvd Ste 120", "Austin", "TX", "78753", "General dentistry practice, three dentists", "2018", "3,100,000", "16", "01/01/2027", "General liability; Businessowners policy", "Lone Star Indemnity", extra=[("Business personal property (USD)", "420,000")])]},
         truth=dict(insured_name="Cobalt Dental Group PLLC", state="TX", city="Austin", revenue=C, employees=16, year_started=2018, effective_date="2027-01-01", lines=["gl", "bop"], bpp_value=420000),
         naics=["621210"]),
    dict(id="SC-05", team="small_commercial", title="Hardware store, WC payroll left blank",
         email="Hi team,\n\nGreenfield Hardware Co. in Boise, family hardware store since 1998. GL and workers' comp effective 3/1. $4.6M revenue, 27 employees. They did not fill in the WC payroll yet, I am chasing it. Loss runs attached.\n\nDana",
         files={"Greenfield_App.pdf": [app("Greenfield Hardware Co.", "", "1801 W State St", "Boise", "ID", "83702", "Retail hardware store; tools, paint and garden supplies", "1998", "4,600,000", "27", "03/01/2027", "General liability; Workers' compensation", "Gem State Mutual"), wc([("ID", "")])],
                "Greenfield_LossRuns.pdf": [loss_runs("Greenfield Hardware Co.", "Gem State Mutual")]},
         truth=dict(insured_name="Greenfield Hardware Co.", state="ID", city="Boise", revenue=4600000, employees=27, payroll=M, year_started=1998, effective_date="2027-03-01", lines=["gl", "wc"], loss_runs=True),
         naics=["444140"]),
    dict(id="SC-06", team="small_commercial", title="Auto repair, loss runs still to come",
         email="Hi team,\n\nTwo Rivers Auto Repair LLC, Omaha NE. General auto repair, started 2011, $1.9M revenue, 9 employees, payroll $480K. GL and WC for 1/1. The client says they will send loss runs next week.\n\nDana",
         files={"TwoRivers_App.pdf": [app("Two Rivers Auto Repair LLC", "", "6120 L St", "Omaha", "NE", "68117", "General automotive repair and maintenance", "2011", "1,900,000", "9", "01/01/2027", "General liability; Workers' compensation", "Plains Mutual"), wc([("NE", "480,000")])]},
         truth=dict(insured_name="Two Rivers Auto Repair LLC", state="NE", city="Omaha", revenue=1900000, employees=9, payroll=480000, year_started=2011, effective_date="2027-01-01", lines=["gl", "wc"], loss_runs=False),
         naics=["811111"]),
    dict(id="SC-07", team="small_commercial", title="Therapy clinic, client corrects headcount",
         email="Team, see the client's note below. Use 12.\n\nDana\n\n---------- Forwarded message ---------\nFrom: Laura Kim <laura@brightsidetherapy.example>\nSubject: Re: insurance renewal\n\nHi Dana, correction to the application: we have 12 full-time employees now, not 9. We hired three therapists in October. Everything else on the app is right.\n\nLaura\n\n> On Nov 18, Dana Whitfield wrote:\n> Thanks Laura, I have your application. GL and workers' comp for 1/1, correct?",
         files={"Brightside_Application.pdf": [app("Brightside Pediatric Therapy LLC", "", "1630 Welton St Ste 300", "Denver", "CO", "80202", "Outpatient pediatric physical, occupational and speech therapy", "2019", "1,600,000", "9", "01/01/2027", "General liability; Workers' compensation", "Front Range Casualty"), wc([("CO", "690,000")])],
                "Brightside_LossRuns.pdf": [loss_runs("Brightside Pediatric Therapy LLC", "Front Range Casualty")]},
         truth=dict(insured_name="Brightside Pediatric Therapy LLC", state="CO", city="Denver", revenue=1600000, employees=12, payroll=690000, year_started=2019, effective_date="2027-01-01", lines=["gl", "wc"], loss_runs=True),
         naics=["621340"]),
    dict(id="SC-08", team="small_commercial", title="Cafe with a DBA",
         email="Hi team,\n\nJuniper Street Cafe LLC, doing business as Juniper Coffee, Portland OR. Coffee bar, no cooking beyond pastries, since 2020. $780K revenue, 8 employees. GL and BOP for 1/1, contents $95K.\n\nDana",
         files={"Juniper_App.pdf": [app("Juniper Street Cafe LLC", "Juniper Coffee", "2340 SE Division St", "Portland", "OR", "97202", "Coffee bar serving espresso drinks and pastries", "2020", "780,000", "8", "01/01/2027", "General liability; Businessowners policy", "Willamette Mutual", extra=[("Business personal property (USD)", "95,000")])]},
         truth=dict(insured_name="Juniper Street Cafe LLC", dba="Juniper Coffee", state="OR", city="Portland", revenue=780000, employees=8, year_started=2020, effective_date="2027-01-01", lines=["gl", "bop"], bpp_value=95000),
         naics=["722515"]),
    dict(id="SC-09", team="small_commercial", title="Pest control in Florida",
         email="Hi team,\n\nMeridian Pest Control Inc., Tampa FL. Residential and commercial pest control since 2006, $5.2M revenue, 41 employees, $2.3M payroll. GL and WC effective 2/1, loss runs attached.\n\nDana",
         files={"Meridian_App.pdf": [app("Meridian Pest Control Inc.", "", "4807 N Armenia Ave", "Tampa", "FL", "33603", "Residential and commercial pest control and termite treatment", "2006", "5,200,000", "41", "02/01/2027", "General liability; Workers' compensation", "Gulf Coast Casualty"), wc([("FL", "2,300,000")])],
                "Meridian_Loss_Runs.pdf": [loss_runs("Meridian Pest Control Inc.", "Gulf Coast Casualty")]},
         truth=dict(insured_name="Meridian Pest Control Inc.", state="FL", city="Tampa", revenue=5200000, employees=41, payroll=2300000, year_started=2006, effective_date="2027-02-01", lines=["gl", "wc"], loss_runs=True),
         naics=["561710"]),
    dict(id="SC-10", team="small_commercial", title="Mover, outside admitted appetite",
         email="Hi team,\n\nAtlas Moving & Storage LLC in Columbus OH, household and office moves plus storage, since 2012. $6.1M revenue, 38 employees, payroll $1.9M. GL and WC for 1/1. Loss runs attached.\n\nDana",
         files={"Atlas_App.pdf": [app("Atlas Moving & Storage LLC", "", "1450 Alum Creek Dr", "Columbus", "OH", "43209", "Household and office moving, local and long distance, with storage", "2012", "6,100,000", "38", "01/01/2027", "General liability; Workers' compensation", "Buckeye Mutual"), wc([("OH", "1,900,000")])],
                "Atlas_LossRuns.pdf": [loss_runs("Atlas Moving & Storage LLC", "Buckeye Mutual")]},
         truth=dict(insured_name="Atlas Moving & Storage LLC", state="OH", city="Columbus", revenue=6100000, employees=38, payroll=1900000, year_started=2012, effective_date="2027-01-01", lines=["gl", "wc"], loss_runs=True),
         naics=["484210"]),
    dict(id="SC-11", team="small_commercial", title="Florist, revenue written as $640K",
         email="Hi team,\n\nWillow Creek Florist, Inc., Raleigh NC. Retail florist and event flowers, opened 2003, about $640K a year, 6 employees. GL and BOP effective 1/15. Contents around $60K, it is on the app.\n\nDana",
         files={"WillowCreek_App.pdf": [app("Willow Creek Florist, Inc.", "", "3020 Hillsborough St", "Raleigh", "NC", "27607", "Retail florist and event floral design", "2003", "640,000", "6", "01/15/2027", "General liability; Businessowners policy", "Tar Heel Mutual", extra=[("Business personal property (USD)", "60,000")])]},
         truth=dict(insured_name="Willow Creek Florist, Inc.", state="NC", city="Raleigh", revenue=640000, employees=6, year_started=2003, effective_date="2027-01-15", lines=["gl", "bop"], bpp_value=60000),
         naics=["459310"]),
    dict(id="SC-12", team="small_commercial", title="Gym, only last year's application attached",
         email="Hi team,\n\nRedline Fitness Studio LLC in Chicago, group fitness studio since 2017. GL only, effective 1/1. I only have last year's application, attached. Revenue is up to $1.2M this year and they have 11 employees now. I asked them to sign a new app.\n\nDana",
         files={"Redline_2026_Application.pdf": [app("Redline Fitness Studio LLC", "", "1418 W Fulton Market", "Chicago", "IL", "60607", "Group fitness classes and personal training", "2017", "900,000", "8", "01/01/2026", "General liability", "Lakefront Casualty", signed="11/14/2025")]},
         truth=dict(insured_name="Redline Fitness Studio LLC", state="IL", city="Chicago", revenue=1200000, employees=11, year_started=2017, effective_date="2027-01-01", lines=["gl"], current_application=False),
         also_ok=dict(revenue=[C], employees=[C]), naics=["713940"]),
    dict(id="MM-01", team="middle_market", title="Machine shop, three lines, clean",
         email="Hi team,\n\nCalder Precision Machining Inc., Rockford IL. CNC machining for aerospace and ag equipment, since 1988. $18.5M revenue, 95 employees, $6.2M payroll. Property, GL and WC effective 1/1. App, SOV, WC supplement and loss runs attached.\n\nMarcus",
         files={"Calder_Application.pdf": [app("Calder Precision Machining Inc.", "", "2201 Harrison Ave", "Rockford", "IL", "61104", "CNC machining of metal parts for aerospace and agricultural equipment makers", "1988", "18,500,000", "95", "01/01/2027", "Property; General liability; Workers' compensation", "Prairie Mutual"), wc([("IL", "6,200,000")])],
                "Calder_SOV.pdf": [sov("2201 Harrison Ave, Rockford IL", "7,400,000", "3,100,000", "Masonry noncombustible", "1988", "Yes")],
                "Calder_LossRuns.pdf": [loss_runs("Calder Precision Machining Inc.", "Prairie Mutual")]},
         truth=dict(insured_name="Calder Precision Machining Inc.", state="IL", city="Rockford", revenue=18500000, employees=95, payroll=6200000, year_started=1988, effective_date="2027-01-01", lines=["property", "gl", "wc"], loss_runs=True, building_value=7400000, construction="masonry_noncombustible", year_built=1988, sprinklered=True),
         naics=["332710"]),
    dict(id="MM-02", team="middle_market", title="Cold storage in California",
         email="Hi team,\n\nBayview Cold Storage LLC, Stockton CA. Refrigerated warehousing for growers, since 2004. $14M revenue, 60 employees. Property and GL effective 2/1. SOV attached.\n\nMarcus",
         files={"Bayview_App.pdf": [app("Bayview Cold Storage LLC", "", "3400 Navy Dr", "Stockton", "CA", "95206", "Refrigerated warehousing and cold storage for produce growers", "2004", "14,000,000", "60", "02/01/2027", "Property; General liability", "Central Valley Indemnity")],
                "Bayview_SOV.pdf": [sov("3400 Navy Dr, Stockton CA", "12,000,000", "1,500,000", "Joisted masonry", "1972", "Yes")]},
         truth=dict(insured_name="Bayview Cold Storage LLC", state="CA", city="Stockton", revenue=14000000, employees=60, year_started=2004, effective_date="2027-02-01", lines=["property", "gl"], building_value=12000000, construction="joisted_masonry", year_built=1972, sprinklered=True),
         naics=["493120"]),
    dict(id="MM-03", team="middle_market", title="Box plant, year built does not match",
         email="Hi team,\n\nSterling Packaging Corp., Allentown PA. Corrugated box manufacturing, since 1979. $22M revenue, 110 employees. Property and GL for 1/1. Their CFO says the plant was built in 1965. SOV attached.\n\nMarcus",
         files={"Sterling_App.pdf": [app("Sterling Packaging Corp.", "", "1700 Union Blvd", "Allentown", "PA", "18109", "Manufacturing of corrugated boxes and shipping containers", "1979", "22,000,000", "110", "01/01/2027", "Property; General liability", "Lehigh Mutual")],
                "Sterling_SOV.pdf": [sov("1700 Union Blvd, Allentown PA", "9,800,000", "2,600,000", "Frame", "1956", "Yes")]},
         truth=dict(insured_name="Sterling Packaging Corp.", state="PA", city="Allentown", revenue=22000000, employees=110, year_started=1979, effective_date="2027-01-01", lines=["property", "gl"], building_value=9800000, construction="frame", year_built=C, sprinklered=True),
         naics=["322211"]),
    dict(id="MM-04", team="middle_market", title="Assisted living, GL needs wholesale",
         email="Hi team,\n\nOakmont Senior Living LLC, Scottsdale AZ. 120-unit assisted living community, since 2015. $19M revenue, 140 employees. Property and GL effective 1/1. SOV attached.\n\nMarcus",
         files={"Oakmont_Application.pdf": [app("Oakmont Senior Living LLC", "", "7700 E Shea Blvd", "Scottsdale", "AZ", "85260", "Assisted living community, 120 units, memory care wing", "2015", "19,000,000", "140", "01/01/2027", "Property; General liability", "Sonoran Indemnity")],
                "Oakmont_SOV.pdf": [sov("7700 E Shea Blvd, Scottsdale AZ", "22,000,000", "2,400,000", "Fire resistive", "2014", "Yes")]},
         truth=dict(insured_name="Oakmont Senior Living LLC", state="AZ", city="Scottsdale", revenue=19000000, employees=140, year_started=2015, effective_date="2027-01-01", lines=["property", "gl"], building_value=22000000, construction="fire_resistive", year_built=2014, sprinklered=True),
         naics=["623312"]),
    dict(id="MM-05", team="middle_market", title="Warehouse, two-state payroll, no loss runs",
         email="Hi team,\n\nTrident Logistics Warehouse Inc., Memphis TN. Third-party general warehousing, since 2010. $16M revenue, 85 employees. GL and WC for 1/1; payroll is split across Tennessee and Mississippi on the supplement. I do not have loss runs yet.\n\nMarcus",
         files={"Trident_App.pdf": [app("Trident Logistics Warehouse Inc.", "", "3800 Lamar Ave", "Memphis", "TN", "38118", "Third-party general warehousing and distribution", "2010", "16,000,000", "85", "01/01/2027", "General liability; Workers' compensation", "Volunteer Casualty"), wc([("TN", "3,400,000"), ("MS", "700,000")])]},
         truth=dict(insured_name="Trident Logistics Warehouse Inc.", state="TN", city="Memphis", revenue=16000000, employees=85, payroll=4100000, year_started=2010, effective_date="2027-01-01", lines=["gl", "wc"], loss_runs=False),
         naics=["493110"]),
    dict(id="MM-06", team="middle_market", title="Brewery, no statement of values",
         email="Hi team,\n\nHawthorne Brewing Company LLC, Asheville NC. Production brewery with a taproom, since 2013. $8.2M revenue, 48 employees. Property and GL for 2/1. The building is masonry noncombustible, built 1998, sprinklered. They still owe us the SOV with values.\n\nMarcus",
         files={"Hawthorne_App.pdf": [app("Hawthorne Brewing Company LLC", "", "95 Riverside Dr", "Asheville", "NC", "28801", "Craft beer brewery with taproom", "2013", "8,200,000", "48", "02/01/2027", "Property; General liability", "Blue Ridge Mutual")]},
         truth=dict(insured_name="Hawthorne Brewing Company LLC", state="NC", city="Asheville", revenue=8200000, employees=48, year_started=2013, effective_date="2027-02-01", lines=["property", "gl"], building_value=M, construction="masonry_noncombustible", year_built=1998, sprinklered=True),
         naics=["312120"]),
    dict(id="MM-07", team="middle_market", title="Builder, headcount does not match",
         email="Hi team,\n\nGranite Peak Builders Inc., Salt Lake City UT. Commercial general contractor, since 2001. $31M revenue, 140 employees, payroll $9.8M. GL and WC for 1/1. Loss runs attached.\n\nMarcus",
         files={"GranitePeak_App.pdf": [app("Granite Peak Builders Inc.", "", "1350 S 300 W", "Salt Lake City", "UT", "84115", "Commercial general contractor for offices, retail and light industrial buildings", "2001", "31,000,000", "104", "01/01/2027", "General liability; Workers' compensation", "Wasatch Casualty"), wc([("UT", "9,800,000")])],
                "GranitePeak_LossRuns.pdf": [loss_runs("Granite Peak Builders Inc.", "Wasatch Casualty")]},
         truth=dict(insured_name="Granite Peak Builders Inc.", state="UT", city="Salt Lake City", revenue=31000000, employees=C, payroll=9800000, year_started=2001, effective_date="2027-01-01", lines=["gl", "wc"], loss_runs=True),
         naics=["236220"]),
    dict(id="MM-08", team="middle_market", title="Plastics plant, sprinklers left blank",
         email="Hi team,\n\nSilverline Plastics Inc., Greenville SC. Injection-molded plastic parts, since 1994. $12.5M revenue, 70 employees. Property only for now, effective 3/1. SOV attached; the client left the sprinkler box blank.\n\nMarcus",
         files={"Silverline_App.pdf": [app("Silverline Plastics Inc.", "", "300 Old Mill Rd", "Greenville", "SC", "29607", "Injection molding of plastic parts for appliance makers", "1994", "12,500,000", "70", "03/01/2027", "Property", "Palmetto Mutual")],
                "Silverline_SOV.pdf": [sov("300 Old Mill Rd, Greenville SC", "6,300,000", "2,200,000", "Joisted masonry", "1958", "")]},
         truth=dict(insured_name="Silverline Plastics Inc.", state="SC", city="Greenville", revenue=12500000, employees=70, year_started=1994, effective_date="2027-03-01", lines=["property"], building_value=6300000, construction="joisted_masonry", year_built=1958, sprinklered=M),
         naics=["326199"]),
    dict(id="MM-09", team="middle_market", title="Imaging center, property and GL",
         email="Hi team,\n\nNorthshore Medical Imaging LLC, Evanston IL. Outpatient MRI and CT center, since 2011. $9.4M revenue, 52 employees. Property and GL effective 1/1. SOV attached.\n\nMarcus",
         files={"Northshore_App.pdf": [app("Northshore Medical Imaging LLC", "", "1000 Central St", "Evanston", "IL", "60201", "Outpatient diagnostic imaging center (MRI, CT, ultrasound)", "2011", "9,400,000", "52", "01/01/2027", "Property; General liability", "North Shore Casualty")],
                "Northshore_SOV.pdf": [sov("1000 Central St, Evanston IL", "4,200,000", "6,800,000", "Masonry noncombustible", "2009", "Yes")]},
         truth=dict(insured_name="Northshore Medical Imaging LLC", state="IL", city="Evanston", revenue=9400000, employees=52, year_started=2011, effective_date="2027-01-01", lines=["property", "gl"], building_value=4200000, construction="masonry_noncombustible", year_built=2009, sprinklered=True),
         naics=["621512"]),
    dict(id="CP-01", team="cyber_pro", title="IT consultancy, cyber and E&O",
         email="Hi team,\n\nVantage Analytics LLC, Boston MA. Data engineering and IT consulting, since 2015. $6.4M revenue, 34 employees. Cyber and tech E&O for 1/1. Cyber supplement attached.\n\nPriya",
         files={"Vantage_App.pdf": [app("Vantage Analytics LLC", "", "60 State St Ste 700", "Boston", "MA", "02109", "Data engineering and IT consulting for mid-size companies", "2015", "6,400,000", "34", "01/01/2027", "Cyber; Technology errors and omissions", "Bay State Specialty")],
                "Vantage_Cyber.pdf": [cyber("120,000", "Yes", "Yes")]},
         truth=dict(insured_name="Vantage Analytics LLC", state="MA", city="Boston", revenue=6400000, employees=34, year_started=2015, effective_date="2027-01-01", lines=["cyber", "eo"], records_count=120000, mfa=True),
         naics=["541512", "541511", "541519"]),
    dict(id="CP-02", team="cyber_pro", title="Dental office without MFA",
         email="Hi team,\n\nLakeside Family Dental PC, Madison WI. Family dentistry, since 2008, $2.7M revenue, 15 employees. Cyber only, effective 1/1. Note they do not have MFA on email or remote access yet. Supplement attached.\n\nPriya",
         files={"Lakeside_App.pdf": [app("Lakeside Family Dental PC", "", "702 N Midvale Blvd", "Madison", "WI", "53705", "Family and cosmetic dentistry", "2008", "2,700,000", "15", "01/01/2027", "Cyber", "Badger Specialty")],
                "Lakeside_CyberSupp.pdf": [cyber("18,000", "No", "No", "Nightly to cloud")]},
         truth=dict(insured_name="Lakeside Family Dental PC", state="WI", city="Madison", revenue=2700000, employees=15, year_started=2008, effective_date="2027-01-01", lines=["cyber"], records_count=18000, mfa=False),
         naics=["621210"]),
    dict(id="CP-03", team="cyber_pro", title="Credit union, cyber needs wholesale",
         email="Hi team,\n\nCrescent Community Credit Union, Spokane WA. Member-owned credit union, since 1952. $40M revenue, 180 employees. Cyber effective 2/1, supplement attached.\n\nPriya",
         files={"Crescent_App.pdf": [app("Crescent Community Credit Union", "", "1520 W Northwest Blvd", "Spokane", "WA", "99205", "Member-owned credit union; deposits, consumer and auto loans", "1952", "40,000,000", "180", "02/01/2027", "Cyber", "Inland Northwest Specialty")],
                "Crescent_Cyber.pdf": [cyber("210,000", "Yes", "Yes")]},
         truth=dict(insured_name="Crescent Community Credit Union", state="WA", city="Spokane", revenue=40000000, employees=180, year_started=1952, effective_date="2027-02-01", lines=["cyber"], records_count=210000, mfa=True),
         naics=["522130"]),
    dict(id="CP-04", team="cyber_pro", title="Staffing firm, record count missing",
         email="Hi team,\n\nPinnacle Staffing Group Inc., Dallas TX. Temporary light-industrial staffing, since 2012. $11M revenue, 30 internal employees. Cyber effective 1/1. They have MFA everywhere; they did not answer the records question on the supplement.\n\nPriya",
         files={"Pinnacle_App.pdf": [app("Pinnacle Staffing Group Inc.", "", "2001 Ross Ave Ste 900", "Dallas", "TX", "75201", "Temporary light-industrial and warehouse staffing", "2012", "11,000,000", "30", "01/01/2027", "Cyber", "Lone Star Specialty")],
                "Pinnacle_Cyber.pdf": [cyber("", "Yes", "Yes")]},
         truth=dict(insured_name="Pinnacle Staffing Group Inc.", state="TX", city="Dallas", revenue=11000000, employees=30, year_started=2012, effective_date="2027-01-01", lines=["cyber"], records_count=M, mfa=True),
         naics=["561320"]),
    dict(id="CP-05", team="cyber_pro", title="Law firm, MFA answers disagree",
         email="Hi team,\n\nArrowhead Law Group LLP, Phoenix AZ. Business litigation firm, since 2005, $8.8M revenue, 41 employees. Cyber for 1/1. The managing partner told me they have MFA on everything. Supplement attached.\n\nPriya",
         files={"Arrowhead_App.pdf": [app("Arrowhead Law Group LLP", "", "2394 E Camelback Rd Ste 600", "Phoenix", "AZ", "85016", "Business litigation and employment law firm", "2005", "8,800,000", "41", "01/01/2027", "Cyber", "Saguaro Specialty")],
                "Arrowhead_Cyber.pdf": [cyber("35,000", "Yes", "No")]},
         truth=dict(insured_name="Arrowhead Law Group LLP", state="AZ", city="Phoenix", revenue=8800000, employees=41, year_started=2005, effective_date="2027-01-01", lines=["cyber"], records_count=35000, mfa=C),
         naics=["541110"]),
    dict(id="CP-06", team="cyber_pro", title="Ad agency in New York, cyber and E&O",
         email="Hi team,\n\nBrightpath Marketing LLC, Brooklyn NY. Digital advertising agency, since 2016. $3.2M revenue, 19 employees. Cyber and media/tech E&O for 2/1. Supplement attached.\n\nPriya",
         files={"Brightpath_App.pdf": [app("Brightpath Marketing LLC", "", "55 Washington St Ste 400", "Brooklyn", "NY", "11201", "Digital advertising and social media agency", "2016", "3,200,000", "19", "02/01/2027", "Cyber; Errors and omissions", "Empire Specialty")],
                "Brightpath_Cyber.pdf": [cyber("40,000", "Yes", "Yes")]},
         truth=dict(insured_name="Brightpath Marketing LLC", state="NY", city="Brooklyn", revenue=3200000, employees=19, year_started=2016, effective_date="2027-02-01", lines=["cyber", "eo"], records_count=40000, mfa=True),
         naics=["541810"]),
    dict(id="CP-07", team="cyber_pro", title="Home health agency, cyber",
         email="Hi team,\n\nEvergreen Home Health Inc., Spokane WA. Skilled home health care, since 2009. $14M revenue, 220 employees. Cyber effective 1/1. Supplement attached.\n\nPriya",
         files={"Evergreen_App.pdf": [app("Evergreen Home Health Inc.", "", "801 W Riverside Ave", "Spokane", "WA", "99201", "Skilled nursing and therapy visits in patients' homes", "2009", "14,000,000", "220", "01/01/2027", "Cyber", "Inland Northwest Specialty")],
                "Evergreen_Cyber.pdf": [cyber("45,000", "Yes", "Yes")]},
         truth=dict(insured_name="Evergreen Home Health Inc.", state="WA", city="Spokane", revenue=14000000, employees=220, year_started=2009, effective_date="2027-01-01", lines=["cyber"], records_count=45000, mfa=True),
         naics=["621610"]),
    dict(id="CP-08", team="cyber_pro", title="Software company over E&O appetite",
         email="Hi team,\n\nKinetic Software Inc., Austin TX. Scheduling software for clinics, sold by subscription, since 2014. $52M revenue, 210 employees. Cyber and tech E&O for 1/1. Supplement attached.\n\nPriya",
         files={"Kinetic_App.pdf": [app("Kinetic Software Inc.", "", "500 W 2nd St Ste 1900", "Austin", "TX", "78701", "Subscription scheduling software for outpatient clinics", "2014", "52,000,000", "210", "01/01/2027", "Cyber; Technology errors and omissions", "Hill Country Specialty")],
                "Kinetic_Cyber.pdf": [cyber("2,400,000", "Yes", "Yes")]},
         truth=dict(insured_name="Kinetic Software Inc.", state="TX", city="Austin", revenue=52000000, employees=210, year_started=2014, effective_date="2027-01-01", lines=["cyber", "eo"], records_count=2400000, mfa=True),
         naics=["513210", "541511"]),
    dict(id="CP-09", team="cyber_pro", title="CPA firm, another client in the thread",
         email="Hi team,\n\nNew one: Copperleaf Accounting PC, Denver CO. Tax and bookkeeping firm, since 2010, $2.1M revenue, 14 employees. Cyber and accountants E&O for 1/1. Supplement attached.\n\nPriya\n\n> From: Priya Raman\n> Sent: Nov 12\n> Subject: Copper Ridge Dental, cyber\n> Hi team, Copper Ridge Dental, Boulder CO, $5M revenue, 28 employees, no MFA. Please quote cyber for 12/1.",
         files={"Copperleaf_App.pdf": [app("Copperleaf Accounting PC", "", "1801 California St Ste 2400", "Denver", "CO", "80202", "Tax preparation, bookkeeping and payroll services for small businesses", "2010", "2,100,000", "14", "01/01/2027", "Cyber; Accountants professional liability", "Rocky Mountain Specialty")],
                "Copperleaf_Cyber.pdf": [cyber("9,500", "Yes", "Yes")]},
         truth=dict(insured_name="Copperleaf Accounting PC", state="CO", city="Denver", revenue=2100000, employees=14, year_started=2010, effective_date="2027-01-01", lines=["cyber", "eo"], records_count=9500, mfa=True),
         naics=["541211", "541213", "541219"]),
]


def write_pdf(path: Path, forms: list[dict]) -> None:
    c = canvas.Canvas(str(path), pagesize=letter, invariant=1)
    for form in forms:
        y = 740
        c.setFont("Helvetica-Bold", 14)
        c.drawString(60, y, form["title"])
        y -= 34
        for label, value in form["rows"]:
            c.setFont("Helvetica", 10)
            c.drawString(60, y, f"{label}:")
            c.drawString(270, y, str(value))
            y -= 22
        c.showPage()
    c.save()


def main() -> None:
    pb = Playbook()
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, case in enumerate(CASES):
        d = OUT / case["id"]
        d.mkdir(exist_ok=True)
        name, addr = PRODUCERS[case["team"]]
        first = case["truth"]["insured_name"]
        sent = f"{['Thu', 'Fri', 'Mon', 'Tue', 'Wed'][i % 5]}, {[19, 20, 23, 24, 25][i % 5]} Nov 2026 {9 + i % 7:02d}:{(i * 7) % 60:02d}:00 -0700"
        header = f"From: {name} <{addr}>\nTo: placement@westline.example\nDate: {sent}\nSubject: New business: {first}\n\n"
        (d / "email.txt").write_text(header + case["email"] + "\n", encoding="utf-8")
        for fname, forms in case["files"].items():
            write_pdf(d / fname, forms)
        form = next(f for forms in case["files"].values() for f in forms if f["title"] == "Commercial Insurance Application")
        boxes = dict(form["rows"])
        truth = dict(case["truth"], naics=case["naics"][0], street=boxes["Mailing address"], postal_code=boxes["City, state, ZIP"].split()[-1])
        expected = {"fields": truth, "naics_ok": case["naics"], "also_ok": case.get("also_ok", {}), **pb.route(truth)}
        rows.append({"id": case["id"], "input": {"id": case["id"]}, "expected": expected, "group": case["team"], "title": case["title"]})
    (ROOT / "data" / "eval_cases.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    print(f"{len(rows)} cases written")


if __name__ == "__main__":
    main()
