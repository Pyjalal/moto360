# MOTO360 pitch script

Built on the structure of the RideGuard pitch that won before: a near-miss scene, the Safety Inequality Gap, frugal innovation with a price, impact and scale, and a moral question to close. Every number below is on a slide and listed in [claims.md](claims.md).

Target length: 5 minutes of talk plus a 2-minute live demo. Slide numbers refer to `MOTO360-pitch.pptx`.

## Scene 1: the near miss (slide 1, 40 s)

**MARIAH:** Two of every three people who die on Malaysian roads are on a motorcycle. Meet Shah. He is late on a delivery and going straight through a junction. He has right of way.

*(Shah mimes riding. A second person steps across his path as the turning car.)*

**MARIAH:** The driver opposite looks, does not see him, and turns.

*(Play the tone. Slide 1 shows the yellow AWAS in the rider's view.)*

**SHAH:** AWAS, right side. I rolled off before I ever saw the car. Three seconds is a long time on a bike.

## Scene 2: the problem and the gap (slides 2-3, 60 s)

**YA WEN:** Shah was lucky. Last year's police figures: 4,542 motorcyclists and pillions killed, out of 6,581 road deaths. Road accidents cost the country at least RM 25 billion in 2023. And 112 p-hailing riders died in 1,242 crashes in four years.

**DEAN:** The classic killer is one pattern: a car turns across a rider who is going straight. The driver did not see the bike.

**YA WEN:** Premium bikes now ship with radar and smart helmets. A kapcai has nothing to retrofit. We call that the Safety Inequality Gap. Since when did safety become something only expensive bikes deserve?

## Scene 3: the solution, end to end (slides 4-5, 70 s)

**MAX:** MOTO360 puts the intelligence in the junction, not the bike. The junction already has a camera.

**SHAH:** Five steps. **See:** the camera feed runs through detection and tracking. **Predict:** we forecast both paths in metres and ask one question: will the turn cross the rider? **Send:** a caution goes over 5G to the phone of the rider who is approaching. **Relay:** the phone hands it to the helmet over Bluetooth. **Warn:** a yellow AWAS in a clear glass cube by the eye, a tone in the ear, and an amber bar in the chin bar.

**SHAH:** Sound and display, both. And the same decision lights the roadside sign for the driver: AWAS MOTOSIKAL.

**MAX:** One amber caution. Never a green light. If the link drops, both displays say SYSTEM UNAVAILABLE.

## Live demo (2 min)

Laptop + iPad. Start the dangerous-turn scenario: tracks appear, the decision changes to conflict with its reasons, the iPad turns amber, and the Connectivity page logs the delivery time. Fallback: the recorded run.

## Scene 4: the evidence (slides 6-7, 60 s)

**SHAH:** We stress-tested the AI on 6,000 simulated encounters with noise and missed detections. All 1,500 true conflicts were warned, with a median 3.2 seconds of lead time. The test also caught a real bug: one in six cars driving straight past raised a false alert. We fixed it. It is now zero in the same test.

**DEAN:** Is it in time? Camera frame to helmet: 169 milliseconds median, 299 at the 99th percentile. The software part is measured; the 5G and Bluetooth hops are modelled and we say so on the slide. That leaves about 2.9 seconds for the rider.

## Scene 5: frugal innovation and scale (slides 8-10, 50 s)

**DEAN:** Every part in the helmet unit is real and orderable: an ESP32, a tiny OLED, a glass cube, a speaker. Bill of materials about RM 180. Target price RM 299, about a 40% margin. The junction needs no new sensor at all.

**MARIAH:** We start with the people who keep Malaysia moving: delivery riders. Phase one, a pilot at three junctions with fifty riders. Phase two, fleets: platforms co-fund units for their riders. Phase three, cities switch on junctions that already have cameras. That is SDG 3.6: halve road deaths.

## Scene 6: honesty and close (slides 11-12, 30 s)

**YA WEN:** What we have not proven: real-footage accuracy, real 5G latency, and that riders react in time. The next 90 days are for exactly that.

**MARIAH:** We began with a question. Is the life of a kapcai rider worth less than the life of a premium rider? Our answer is no. We are MOTO360. Help us close the Safety Inequality Gap.

---

## Shah's parts: the mnemonic

Shah has four moments. Remember **"S-P-S-R-W, then 6-3-0"**.

**1. The scene (one line):** "AWAS, right side. I rolled off before I ever saw the car. Three seconds is a long time on a bike."
Hook: *AWAS, off, three.*

**2. The five steps: "Some People Send Real Warnings"**

| Letter | Step | Say |
|---|---|---|
| **S**ome | See | camera, detection and tracking |
| **P**eople | Predict | forecast both paths: will the turn cross the rider? |
| **S**end | Send | caution over 5G to the rider's phone |
| **R**eal | Relay | phone to helmet over Bluetooth |
| **W**arnings | Warn | AWAS in the eye, tone in the ear, amber bar |

**3. The tag line:** "Sound and display, both. Same decision lights the roadside sign."
Hook: *ear, eye, road.*

**4. The evidence: "6-3-0"**

- **6**,000 simulated encounters, all 1,500 true conflicts warned
- **3**.2 seconds median lead time
- **0** false alerts on through traffic, after fixing a bug that was 1 in 6

If you blank, say the letters out loud in your head: See, Predict, Send, Relay, Warn. Then 6, 3, 0.
