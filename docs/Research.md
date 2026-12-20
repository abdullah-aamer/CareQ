# 10. References

[CareQ requirements specification](CareQ-SRS.pdf) · [Editable report](CareQ-SRS.docx)

## Project documents

1. NUTECH, Department of Computer Science, “Software Engineering PBL and SRS template, BSCS 25-C,” 23 November 2026.
2. M. Abdullah Bin Aamer, M. Kabeer Atif, W. Ali Taimoor and H. Ullah, “Smart Appointment and Digital Token Management System with Live Queue Tracking,” project proposal, 12 October 2026.

## Clinic research and design decisions

This review draws on public clinic listings and appointment services checked on 19 December 2026. Rawalpindi provides the examples for the directory. CareQ runs its own appointment system and does not exchange patient data with these facilities.

| Reference | Information used | Design decision |
| --- | --- | --- |
| [Westridge Medical Healthcare](https://www.westridgehealthcare.com/) and [contact page](https://www.westridgehealthcare.com/contact) | General practice near Chourh Chowk, a public phone, separate daytime and evening sessions and a directions link | Display both daily periods and account for the afternoon break when computing a teaching estimate. Keep the local queue separate from the external listing. |
| [Google Maps location supplied by Westridge](https://www.google.com/maps/search/?api=1&query=J264%2B2C+Rawalpindi) | J264+2C Rawalpindi, the clinic’s published Plus Code | Provide an opt-in map and a direct link. A visitor can also use the text address. The interactive map was not independently verified during testing. |
| [oladoc, Umer Clinic](https://oladoc.com/pakistan/rawalpindi/dr/general-physician/asad-ur-rehman-gp/2415382) | Address, practice details and availability on a provider-specific page | Keep the date and window explicit, and give visitors a source for current information. |
| [oladoc, Rehman Family Clinic](https://oladoc.com/pakistan/rawalpindi/h/rehman-family-clinic/14718) | Facility location and the distinction between opening and consultation hours | Use a separate clinic directory. Search links for these two clinics use the published addresses. They are not independently verified Google place IDs. |
| [Marham, Rawalpindi provider listing](https://www.marham.pk/doctors/rawalpindi/internal-medicine/dr-brig-r-muhammad-asif) | Separate waiting and consultation information, location and availability | Label estimated wait separately from the reserved arrival time. No ratings or consultation fees were imported. |

The capacity of three reservations per window, ten-minute service estimate and check-in-first rule are **project decisions**. They do not describe the operating policy or performance of the listed clinics. Verify real contact details before relying on them.

## Implementation and testing

| Documentation | Application in CareQ |
| --- | --- |
| [Pallets, Serving Flask with Waitress](https://flask.palletsprojects.com/en/stable/deploying/waitress/) | Running the local server |
| [Python Software Foundation, sqlite3](https://docs.python.org/3/library/sqlite3.html) | Database connections and transactions |
| [Microsoft, Playwright for Python](https://playwright.dev/python/docs/intro) | Testing the patient, reception and doctor portals in separate sessions |
| [GitHub, Adding a file to a repository](https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository) | Publishing the source files |

## Assets and privacy

- The doctor illustration represents a fictional clinician. The external [Westridge gallery](https://www.westridgehealthcare.com/gallery) remains on the source site. No third-party clinic or patient photos are bundled.
- DM Sans regular and bold are stored locally under the [SIL Open Font License](../static/OFL.txt).
- Directions and map requests use public location text only. No patient fields are included in the URLs. A user who chooses to load external content contacts Google or the linked provider.
- The CareQ name is used for coursework. Other healthcare products use the same name. No commercial trademark clearance or endorsement is claimed.
