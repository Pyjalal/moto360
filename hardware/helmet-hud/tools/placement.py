"""Board outline and footprint placement (mm, origin = board top-left corner).

x runs along the length (USB end at x = 0, antenna end at x = BOARD_W).
y = 0 is the edge that faces up toward the rider's eye when fitted.
PLACE[ref] = (x, y, rotation_deg[, side])
"""
BOARD_W, BOARD_H, CORNER_R = 58.0, 20.0, 1.5

POWER_NETS = {'VBUS', 'VBAT', 'VSYS', '+3V3', 'BATT_N', 'GND', 'OLED_VCC', 'FET_D', 'LED_K', 'SPK_P', 'SPK_N'}
NET_ORDER_FIRST = ['USB_DP', 'USB_DM', 'CC1', 'CC2']

PLACE = {
    # --- ends ---
    'J1': (3.15, 10.0, 270),          # USB-C, mouth at the x = 0 edge
    'U1': (47.05, 10.0, 270),         # ESP32-C3-MINI-1, antenna toward x = BOARD_W
    # --- amber bar + light sensor along the top edge ---
    'D1': (4.0, 1.5, 0), 'R18': (4.0, 3.3, 0),
    'Q4': (7.1, 1.5, 0), 'R16': (7.1, 3.3, 0),
    'D2': (10.2, 1.5, 0), 'R19': (10.2, 3.3, 0),
    'D3': (15.5, 1.5, 0), 'R20': (15.5, 3.3, 0),
    'Q1': (18.2, 5.5, 0), 'R21': (18.2, 8.0, 0), 'R4': (34.3, 9.6, 90),
    # --- charger ---
    'U2': (12.3, 7.5, 0), 'C1': (10.5, 11.3, 0), 'C2': (14.5, 11.3, 0), 'R3': (15.0, 13.0, 0),
    'U4': (11.0, 14.0, 0), 'R1': (9.9, 16.6, 0), 'R2': (9.9, 17.8, 0),
    'SW1': (14.5, 18.2, 0), 'R17': (18.6, 18.6, 0),
    # --- display pod cable (mouth at the top edge) and its supply diode ---
    'J3': (24.0, 3.45, 180),
    'D5': (30.6, 5.2, 0), 'C11': (31.6, 2.0, 0),
    'R12': (29.0, 2.0, 0), 'R13': (29.0, 3.3, 0),
    # --- audio amplifier ---
    'U6': (36.0, 4.2, 0), 'C13': (35.0, 1.2, 0), 'R22': (35.0, 7.1, 0), 'C12': (37.8, 1.2, 0),
    'J5': (39.9, 4.0, 0), 'J6': (39.9, 6.6, 0),      # speaker wire pads, top side beside the amplifier
    # --- regulator and power path ---
    'U3': (22.5, 8.7, 0), 'C5': (20.9, 11.2, 0), 'C6': (24.1, 11.2, 0),
    'Q3': (27.3, 8.7, 0), 'R7': (27.3, 11.2, 0),
    'D4': (31.3, 7.7, 0), 'C4': (31.3, 9.7, 0),
    # --- second battery protection ---
    'U5': (21.0, 14.3, 0), 'Q2': (27.6, 14.3, 0),
    'R5': (20.0, 17.2, 0), 'C3': (22.2, 17.2, 0), 'R6': (24.4, 17.2, 0),
    'R14': (26.6, 17.2, 0), 'R15': (28.8, 17.2, 0), 'C10': (31.0, 17.2, 0),
    # --- module support parts, beside the pins they serve ---
    'C7': (49.8, 1.2, 0), 'C8': (49.7, 2.55, 0), 'R11': (47.6, 2.55, 0),
    'R8': (45.6, 2.55, 0), 'C9': (45.6, 1.45, 0),
    'R9': (34.3, 15.9, 90), 'R10': (34.3, 13.7, 90),
    # --- bottom side: battery wire pads and test pads, under the module ---
    'J2': (44.0, 14.6, 90, 'B'), 'J4': (44.0, 17.3, 90, 'B'),
    'TP1': (45.4, 6.8, 0, 'B'), 'TP2': (44.2, 11.0, 0, 'B'),
    'TP5': (49.6, 6.8, 0, 'B'), 'TP6': (47.4, 10.0, 0, 'B'),
}

import pcbnew as _p
SILK = [
    ('MOTO360 HUD rev B', 26.5, 19.0, dict(size=0.8)),
    ('BAT+', 44.0, 12.95, dict(size=0.8, layer=_p.B_SilkS)),
    ('BAT-', 44.0, 19.05, dict(size=0.8, layer=_p.B_SilkS)),
    ('SPK', 39.2, 8.7, dict(size=0.7)),
]
