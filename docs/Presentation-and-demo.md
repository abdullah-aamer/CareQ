# CareQ team presentation and live demonstration

Allow six minutes. The roles below are suggested speaking assignments, not a record of individual contributions. Use the actual application as the visual aid. Keep the SRS and screenshots available if the projector or network fails.

## Before the group starts

- Start practice mode and confirm the banner shows 10 AM. For a clean queue use a fresh private data folder. Set the two staff passwords before sharing the screen.
- Prepare separate browser profiles for a patient, reception, the doctor and a guest. Do not use several private windows from the same browser as if they were different users.
- Keep the [system flow](diagrams/System-flow.pdf), [database model](diagrams/ER-model.pdf) and [test results](test-results.txt) open in local tabs. The map is optional.
- Use the names and numbers below only as fictional classroom data. If you have rehearsed with them, choose new ones or resume the existing visit.

## 0:00–1:00 · Muhammad Abdullah Bin Aamer

**Show the home screen and establish the problem.**

“A patient books for 10:30 and arrives to find two people already at the desk. Is the patient first because they booked, or third because two people have checked in? Our solution separates an arrival window from the order of service. It gives the patient a reference at booking and creates a numbered place only after arrival.”

Open **Clinic info**. Explain the clinic hours and show one example from the Rawalpindi directory. State that the teaching application has no booking connection with those facilities. Return Home.

## 1:00–2:15 · Muhammad Kabeer Atif

**Show the patient flow.**

Choose **Book appointment**, create a fictional patient named Ayesha Noor with mobile 03000000001, and choose today. Save the reference. Move the appointment to another window. The reference remains the same.

“Availability comes from the database. Only three reservations fit in one window. An active visit prevents the same mobile from holding another place that day. There is still no token because arrival is unconfirmed.”

## 2:15–3:45 · Wahab Ali Taimoor

**Show how both types of visitor join one line.**

In the receptionist profile, use **Add walk-in** for Zain Shah, 03000000002, then Ali Mir, 03000000003. Search for Ayesha’s reference, click **Check in** and confirm arrival. In a clean queue her number will be A-003. Show the patient dashboard in its own profile.

“Ayesha now has two people ahead. Each position represents ten estimated minutes. Her token stays the same if her position changes. A unique database constraint stops two staff members from checking her in twice.”

## 3:45–5:15 · Haseeb Ullah

**Show live updates and an exception.**

Call the first token from the doctor dashboard. In the guest profile, track Ayesha’s token. Show the 20-minute estimate and the absence of patient names. Complete the first visit, call the next and bring the guest window to the front. The estimate becomes 10 minutes. Pause service and resume it. If time permits, skip A-002 and restore it behind A-003.

“The doctor and receptionist see the same queue. If someone misses a turn, we keep their token and change their place in line. A paused service stops calls and hides unreliable waiting estimates.”

## 5:15–6:00 · Closing and evidence

Open the test log. Show TC-15 and TC-17, then the table in [Section 6 of the SRS](CareQ-SRS.pdf).

“Twenty backend checks passed. We also opened independent browser sessions and checked that a completion changed the waiting time elsewhere. Our local deployment saves the queue across restarts. A real clinical rollout would need verified identities, an approved data policy and clinical partners.”

## Viva preparation

| Likely question | Short answer |
| --- | --- |
| Why separate booking from check-in? | A reservation controls expected arrivals. A token represents a visitor who is present. |
| Why use SQLite? | One local service and one small queue fit a file-based database. It supports transactions and constraints without a separate database server. |
| How do concurrent updates work? | An immediate write transaction serializes competing changes. The server rechecks eligibility before committing and the database enforces unique daily numbers. |
| How does a skipped patient return? | The original token stays unchanged. The order value is set to the current maximum plus one. |
| Why polling instead of WebSockets? | Four-second polling is simple to inspect and demonstrate for a small local installation. It has a predictable delay and does not provide instant push updates. |
| Can a guest cancel an appointment by guessing a token? | No. Mutations require a signed-in role and the patient must own the appointment unless reception is assisting. |
| Why is a desk booking missing from a patient account? | The desk’s typed mobile is not proof of identity. The guest can track the issued reference instead. |
| What would you change for multiple doctors? | Add doctor and session identifiers, scope uniqueness and ordering to those identifiers, and test simultaneous independent queues. |
| How do you demonstrate when the clinic is closed? | Practice mode uses the same rules with a 10 AM clock and a separate persistent database. |
