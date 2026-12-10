# Demo run-of-show

A 2-minute live demo on a laptop, with an optional iPad as the roadside sign and a phone as the helmet relay. Everything on screen is computed live; the vehicles are simulated and labelled **synthetic**.

## Start (two terminals, from the repo root)

```
python -m pip install -r backend/requirements-dev.txt      # first time only
npm --prefix frontend install                              # first time only

python -m uvicorn main:app --app-dir backend --host 0.0.0.0 --port 8000
npm --prefix frontend run dev -- --host
```

Open `http://localhost:5173/live-demo` on the laptop.

For a clean slate before judges arrive, stop the backend, delete `moto360.sqlite3*` in the folder you started it from, and start it again.

### iPad as the roadside sign (optional)

Put the iPad on the same Wi-Fi or hotspot as the laptop. Find the laptop's address with `ipconfig` (for example `192.168.1.23`) and open `http://192.168.1.23:5173/roadside-display` on the iPad. Allow Python and Node through the Windows firewall when asked.

Same-hotspot LAN is **not** cellular proof. Say so. The Connectivity page records the mode as `local`.

### Phone as the helmet relay (optional)

Open `http://localhost:8000/companion/` in a second laptop window and choose the simulated helmet. It mirrors what the helmet would show. A real phone needs HTTPS or USB port forwarding for Bluetooth, and there is no helmet hardware yet.

## Script

| Step | Do | Say | If it fails |
|---|---|---|---|
| 1 | Live Demo, press **V01 Normal traffic** | "A car goes straight past. The engine stays on monitoring. No false alert." | Press it again; each run uses new speeds |
| 2 | Press **V02 Dangerous turn** | "Now the car turns across the rider. Watch the decision: caution, then conflict, with its reasons. Lead time about three seconds." | Refresh the page; check the status pill says ONLINE |
| 3 | Point at the iPad or the mirror panel | "The same decision lights the roadside sign for the driver and the helmet for the rider. One amber message. Never a green light." | Use the mirror panel on the laptop |
| 4 | Drag **Car crosses** to 1.5 s after, press V02 | "Nothing is scripted. Change the timing and the engine recalculates." | Skip |
| 5 | Press **V03 Car waits** | "A car waiting in the pocket still gets a caution. We prefer a cautious warning to a missed one." | Skip |
| 6 | Open **Connectivity** | "Every warning is logged from creation to the display's acknowledgement. This is loopback or LAN, not 5G; the cellular hop is still to be measured." | Show Insights instead |
| 7 | Open **Operator Workflow** | "The conflict opened an incident for review. The operator classifies it; the warning never waits for them." | Skip |
| 8 | Open **Safety Lab**, then **Insights** | "The same engine replays scenes and compares interventions; Insights compares three models on a frozen holdout." | Use the deck slide |
| 9 | Press **Stop** in Live Demo | "With no data, the system says unavailable. It never says safe." | |

## What is and is not real

- **Real:** the prediction engine, warning store with expiry, display acknowledgement, latency log, incident workflow, and the UI. All run live.
- **Simulated:** the vehicles. Positions come from a physics model with detection noise and missed frames.
- **Not shown:** camera video (no authorised or generated footage is in the repo; the vision pipeline needs `ultralytics` and a clip), a real 5G link, and the helmet hardware.

Do not say the system has prevented a crash, that it is validated, or that it is a world first.
