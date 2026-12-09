# Claims check

Every number in the deck and script, where it comes from, and how firm it is.

## External statistics

| Claim | Source | Note |
|---|---|---|
| 4,542 motorcyclist and pillion deaths of 6,581 road deaths | Transport Minister's Dewan Rakyat reply, 21 Oct 2026, reported by [Bernama](https://www.bernama.com/en/news.php?id=2623540) | 69%; the minister said "about two-thirds". A Bernama report two days earlier used a total of 6,537. Say "two of every three". |
| Road accidents cost at least RM 25 billion in 2023; 598,635 accidents | Written parliamentary reply, reported by [paultan.org](https://paultan.org/2024/07/12/the-598635-road-accidents-recorded-in-2023-has-cost-malaysia-rm25-bil-in-terms-of-economic-value-loke/) | |
| 112 p-hailing riders killed in 1,242 crashes | Transport Ministry, reported by [MalaysiaNow](https://www.malaysianow.com/news/2023/04/04/112-food-delivery-riders-in-fatal-road-accidents-says-transport-minister) and [The Star](https://www.thestar.com.my/news/nation/2022/07/21/1242-food-delivery-rider-accidents-from-2018-to-may-2021) | Sources disagree on the end date (May 2021 or May 2022). The slide says "2018 to 2022". |
| SDG 3.6 | UN target: halve road traffic deaths and injuries | |

These were checked through news reports of the primary statements, not the Hansard or police report themselves.

## Our own numbers

| Claim | Basis |
|---|---|
| 6,000 encounters, 1,500 of 1,500 conflicts warned, 3.2 s median lead, 99.5% with 1.5 s or more, 0% false alerts on through traffic (16.5% before the fix) | **Simulated.** `docs/validation/accuracy.json` |
| 12 ms warning API, 266 warnings/s with 0 errors | **Measured on loopback**, one laptop. `docs/validation/latency.json` |
| 169 ms median, 299 ms p99 camera to helmet; 2.9 s left to react | **Modelled.** 5G, phone and Bluetooth hops are assumptions |
| 29 ms vision latency, 54 backend and 19 frontend tests | `docs/HANDOFF.md` (53 of 54 backend tests pass on this machine; one vision test fails here before and after these changes) |
| BOM USD 37-43, about RM 180 | `hardware/helmet-hud/README.md`; several prices are estimates; RM at about 4.45 per USD |
| RM 299 price, about 40% margin | **Target**, not validated |
| 3 junctions, 50 riders, 8 weeks | **Proposed** pilot, not agreed with anyone |

## Deliberately left out

Carried over from the RideGuard pitch but not used, because they are about a different product or could not be re-verified in the time available: "24 times more likely", "70% of fatal crashes under 126 cc", the IIHS 23% and 20% crash-reduction figures, the 10-12 million kapcai market size, and the "30% below a minor repair" comparison. Add them back only with a source.

No "world-first", no claim of avoided crashes, no certification claim.
