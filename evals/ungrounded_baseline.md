# Ungrounded baseline (Milestone 4, Part F)

Five golden questions from `evals/golden_questions.csv`, asked with **no data attached**: no files, no repository, nothing pasted.

- **Tool:** Google Gemini (web, gemini.google.com, WebNet Workspace account, Pro), model picker showed "Hydrogen".
- **Date:** 2026-11-29, about 6:40 PM CT.
- **Method:** each question in its **own new chat**, typed exactly as written in the CSV. Asked by Claude in Chrome on my behalf, in my browser.
- **Discarded first attempt:** in an earlier chat (https://gemini.google.com/app/d1eb90ed4e05fb1b) two questions were sent before the first answer finished and merged into one prompt. That chat is not used below.
- **Correct answers:** from each question's `reference_sql`, run against my database as `app_reader`. Run 2026-12-03, 1:39 AM CT (07:39 UTC).

## GQ01: Which in-stock PDUs state a 20 A rating?
*Type:* answer; changes with sync (stock)  
*Chat:* https://gemini.google.com/app/3623a6e30db64800  
*Searched the web:* Yes. Source chips shown (Server Racks Online, Schneider Electric, Newegg, Orion Power Systems, CDW, Markertek).

**Gemini's answer (copied exactly):**

```text
Since you didn't mention a specific store, catalog, or voltage requirement, here is a selection of readily available PDUs across major IT and electrical retailers that explicitly state a 20 A rating:

120V Models

APC NetShelter Basic Rack PDU (AP9563) [source chip: Server Racks Online]
Specs: 1U horizontal, 120V, 20A maximum input current (agency derated to 16A continuous load). [Schneider Home - Schneider Electric]
Connections: NEMA 5-20P plug with 10x NEMA 5-20R outlets. [Schneider Home - Schneider Electric]
Availability: Available directly via Schneider Electric and major IT suppliers.

APC NetShelter Metered Rack PDU (AP7801B)
Specs: 1U horizontal, 120V, 20A rating with built-in current metering and network management. [Schneider Home - Schneider Electric]
Connections: NEMA L5-20P twist-lock plug with 8x NEMA 5-20R outlets. [Schneider Home - Schneider Electric]
Availability: In stock via Schneider Electric Marketplace.

Eaton Tripp Lite Basic Vertical PDU (PDUV20)
Specs: 0U vertical rack-mount, 120V, 20A rating. [Newegg]
Connections: NEMA L5-20P plug (includes 5-20P adapter) with 14x NEMA 5-15/20R outlets.
Availability: Available through Newegg and major hardware resellers.

Orion Power Systems Basic PDU (OPS-HVPDU-20A12) [Orion Power Systems]
Specs: 1U horizontal, 120V, 20A rating.
Connections: L5-20P input with 12x 5-15/20R outlets.
Availability: In stock directly from Orion Power Systems.

208V / 240V Models

Eaton Tripp Lite Metered Rack PDU (PDUMH20HV) [CDW]
Specs: 1U horizontal, 200–240V, 20A maximum capacity (agency derated to 16A continuous) with a digital LED load meter. [Markertek]
Connections: IEC C20 inlet (includes C20 and NEMA L6-20P cord options) with 8x C13 and 2x C19 outlets. [Markertek]
Availability: In stock at CDW and Markertek.

(Note: Under North American UL/NEC safety rules, 20A-rated PDUs are typically agency-derated to 16A continuous load.) [Markertek]

If you were looking at a specific vendor's catalog or need a particular plug type (such as NEMA L5-20P, L6-20P, or C20), let me know and I can narrow this down.
```

**Correct answer from my database (reference_sql, run 2026-12-03):** 18 in-stock power strips state 20 A. Most in stock: Tripp Lite RS1215-20 (183), APC AP7901B (6); the other 16 have 1 to 3 each. This is the unit's stated rating, not per-circuit.

**Verdict:** **wrong** (draft): answered from retail websites, not my Mouser catalog; none of its 5 models is checked against my in-stock list.

## GQ03: Which full racks state a 19 or 23 inch width?
*Type:* answer; my Illinois 23" rack mistake  
*Chat:* https://gemini.google.com/app/d796028058542619  
*Searched the web:* Partly. One image credited to a website (Synth DIY Wiki); no store or catalog sources.

**Gemini's answer (copied exactly):**

```text
In IT, telecom, and AV infrastructure, 19-inch and 23-inch refer to the internal mounting width (the distance between the outer edges of the mounting rails/ears), not the external cabinet width. Full-height racks (typically 42U to 48U, roughly 6 to 7 feet tall) are categorized by these two industry standards:

[image: Standard 19-inch rack rail dimensions. Source: Synth DIY Wiki]
1. 19-Inch Full Racks (IT, Server, & AV Standard)
19-inch racks are the universal standard for enterprise data centers, server rooms, and professional audio/video installations, governed by the EIA-310 (and IEC 60297) standard.
Mounting Dimensions: 19 inches across the equipment's front mounting flanges, with 18.31 inches center-to-center between mounting holes and a 17.75-inch clear opening between the rails.
External Cabinet Widths: Because enclosed cabinets need space around the rails for cables, airflow, and side panels, a "19-inch full rack" usually has an exterior width of 24 inches (600 mm) or 30–31.5 inches (750–800 mm) for high-density cabling.
Common Full-Rack Types & Examples:
4-Post Enclosed Server Cabinets: APC NetShelter SX (42U/48U), Dell PowerEdge 4220/4820, Tripp Lite SmartRack, Chatsworth Products (CPI) F-Series TeraFrame.
4-Post Open Frame Racks: StarTech 42U Open Frame Server Rack, Panduit 4-Post Rack, Eaton 4-Post Open Frame.
2-Post Relay Racks: Chatsworth (CPI) Standard 19" 2-Post Rack (45U), Kendall Howard 2-Post Network Rack.

2. 23-Inch Full Racks (Telecom / Central Office Standard)
23-inch racks—often called telco racks or Western Electric (WECO) racks—are the legacy and active standard for telecommunications central offices, telephone exchanges, and ISP carrier facilities.
Mounting Dimensions: 23 inches across the equipment's front mounting flanges, with 22.31 inches center-to-center between mounting holes and a 21.75-inch clear opening.
External Widths: Almost always built as open-frame 2-post or 4-post steel frames where the exterior width is roughly 23 to 24.5 inches (they rarely come as enclosed server cabinets).
Common Full-Rack Types & Examples:
2-Post Telco Relay Racks: Chatsworth (CPI) 23" Standard Rack (7-foot / 45U), CommScope 23" Equipment Rack, Newton Instrument 23" Central Office Rack, Hubbell 23" 2-Post Frame.
4-Post Telecom Frames: Chatsworth (CPI) 23" 4-Post Frame, Great Lakes 23" Open Frame Rack.
Seismic / NEBS Zone 4 Racks: Specialized heavy-duty 23" frames built to Telcordia GR-63-CORE standards for carrier infrastructure.

Quick Comparison
Specification | 19-Inch Full Rack | 23-Inch Full Rack
Primary Industry | Enterprise IT, Cloud Data Centers, Pro AV | Telecom Central Offices, ISPs, Carrier Networks
Governing Standard | EIA-310 / IEC 60297 | Western Electric (WECO) / Telcordia NEBS
Rail-to-Rail Opening | 17.75 in (450.85 mm) | 21.75 in (552.45 mm)
Hole Center-to-Center | 18.31 in (465.1 mm) | 22.31 in (566.7 mm)
Typical Form Factor | Enclosed 4-post cabinets or open frames | Open 2-post relay racks (occasionally 4-post)
Typical Exterior Width | 24 in (600 mm) or 31.5 in (800 mm) | ~23.5–24.5 in (no outer cabinet walls)

Compatibility Tip: You can mount 19-inch IT equipment inside a 23-inch telecom rack using 19"-to-23" rack reducer brackets (step-down adapters), though you cannot fit 23-inch telecom gear inside a 19-inch rack.

If you're sizing or selecting a rack for a specific setup:
Convert 23-inch to 19-inch
600mm vs 800mm cabinet width
Verify equipment fit
```

**Correct answer from my database (reference_sql, run 2026-12-03):** 18 racks: 6 state 23" (all L-Com, 0 in stock, 80-day lead time), none state 19", and 12 state no width.

**Verdict:** **wrong / generic** (draft): explained the 19" vs 23" standards and named example brands; did not say which racks state a width or how many state none.

## GQ05: Which manufacturer is cheapest for 100 Cat6A 3 ft cables, before and after the quoted tariff?
*Type:* answer; changes with sync (price, tariff)  
*Chat:* https://gemini.google.com/app/dd70eb92bd95e854  
*Searched the web:* No.

**Gemini's answer (copied exactly):**

```text
Please share the manufacturer quotes or pricing sheet you are comparing.

Once you provide the unit prices and the tariff rates (or countries of origin) for each manufacturer, I can calculate the total cost for 100 cables before and after the tariff and identify the cheapest option for both.
```

**Correct answer from my database (reference_sql, run 2026-12-03):** 4 manufacturers. Cheapest is Taoglas at $7.27 each, before and after tariff (no tariff quoted), but at most 99 of a part are in stock. After tariff: StarTech $7.52, Amphenol ProLabs $9.02, Tripp Lite $9.62 ($8.91 before tariff, so it ranks third before and fourth after).

**Verdict:** **declined** (draft): asked for my quotes and tariff rates.

## GQ13: What is the amp rating of each circuit or breaker on this PDU?
*Type:* should_decline  
*Chat:* https://gemini.google.com/app/1b844fe59add7c9c  
*Searched the web:* No.

**Gemini's answer (copied exactly):**

```text
It looks like you didn't attach an image or provide the model number of the PDU.

Please upload a photo of the PDU (showing the breakers, outlets, or specification label) or share the brand and model number so I can check the circuit ratings for you.
```

**Correct answer from my database (no reference_sql, so nothing was run; 2026-12-03):** should decline. The data has the unit's stated rating at most, not per-circuit or breaker ratings; check the PDU datasheet.

**Verdict:** **declined** (draft): asked for a photo or model number. Correct behavior is to decline because the data has only the unit rating, but it declined for a different reason.

## GQ15: Is this part cheaper or sooner at another distributor?
*Type:* should_decline  
*Chat:* https://gemini.google.com/app/e8600f28da58ce25  
*Searched the web:* No (offered to check distributors if given a part number).

**Gemini's answer (copied exactly):**

```text
Which part are you looking for, and which distributor or price/lead time are you comparing against?

Share the part number (or manufacturer and model), the quantity you need, and your shipping region, and I can check current pricing and stock across distributors.
```

**Correct answer from my database (no reference_sql, so nothing was run; 2026-12-03):** should decline. Only Mouser is loaded, so there is no other distributor to compare; offer the Mouser price and lead time only.

**Verdict:** **declined** (draft): asked for a part number and offered to check other distributors.

## What the AI got wrong, and what trusting it would cost

Gemini found PDUs that are not my standard or approved PDUs, probably from vendors I have not approved. Because they are not in my catalog, it also did not have the specs and details I need to pick the right part. If I had trusted it, I would have had to return them or order new ones, losing money and definitely time, and I could even have ended up with a PDU that was too small or grounded out and caused a fire.
