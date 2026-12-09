"""Parts table for the helmet HUD: the single source for schematic and BOM.

Coordinates are schematic grid units of 2.54 mm. Pinouts and footprints are
checked against datasheets in ../datasheet-notes/parts-verification.md.
"""
G = 2.54
R0402 = 'Resistor_SMD:R_0402_1005Metric'
C0402 = 'Capacitor_SMD:C_0402_1005Metric'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
SOT23 = 'Package_TO_SOT_SMD:SOT-23'

PARTS = []
TEXTS = []
FLAGS = []


def part(ref, sym, value, gx, gy, nets, fp='', mpn='', lcsc='', **kw):
    PARTS.append(dict(ref=ref, sym=sym, value=value, x=gx * G, y=gy * G,
                      nets={str(k): v for k, v in nets.items()}, fp=fp, mpn=mpn, lcsc=lcsc, **kw))


def R(ref, value, gx, gy, a, b, lcsc='', **kw):
    part(ref, 'Device:R', value, gx, gy, {1: a, 2: b}, R0402, lcsc=lcsc, **kw)


def C(ref, value, gx, gy, a, b, fp=C0402, lcsc='', **kw):
    part(ref, 'Device:C', value, gx, gy, {1: a, 2: b}, fp, lcsc=lcsc, **kw)


_flag = [0]


def flag(net, gx, gy):
    _flag[0] += 1
    part(f'#FLG{_flag[0]:02d}', 'power:PWR_FLAG', 'PWR_FLAG', gx, gy, {1: net})


def title(txt, gx, gy, size=2.5):
    TEXTS.append((txt, gx * G, gy * G, size))


# ---------------- custom symbols (written to hud.kicad_sym) ----------------
_esp_nc = [4, 7, 9, 10, 15, 17, 24, 25, 28, 29, 32, 33, 34, 35]
_esp_gnd = [2, 11, 14] + list(range(36, 54))
CUSTOM_SYMBOLS = [
    dict(name='ESP32-C3-MINI-1', ref='U', footprint='hud:ESP32-C3-MINI-1',
         datasheet='https://documentation.espressif.com/esp32-c3-mini-1_datasheet_en.pdf',
         descr='ESP32-C3 Wi-Fi + Bluetooth LE 5 module, PCB antenna, 4 MB flash. '
               'Land pattern identical to ESP32-C6-MINI-1 (datasheet v2.2 fig. 11-1).',
         left=[('3', '3V3', 'power_in'), ('8', 'EN', 'input'), ('23', 'IO9/BOOT', 'bidirectional'),
               ('22', 'IO8', 'bidirectional'), ('5', 'IO2', 'bidirectional'),
               ('26', 'IO18/USB_D-', 'bidirectional'), ('27', 'IO19/USB_D+', 'bidirectional'),
               ('30', 'RXD0', 'bidirectional'), ('31', 'TXD0', 'bidirectional')],
         right=[('12', 'IO0/ADC1_0', 'bidirectional'), ('13', 'IO1/ADC1_1', 'bidirectional'),
                ('6', 'IO3/ADC1_3', 'bidirectional'), ('18', 'IO4', 'bidirectional'),
                ('19', 'IO5', 'bidirectional'), ('20', 'IO6', 'bidirectional'),
                ('21', 'IO7', 'bidirectional'), ('16', 'IO10', 'bidirectional')],
         bottom=[('1', 'GND', 'power_in')],
         hidden=[(str(n), 'GND', 'passive', '1') for n in _esp_gnd]),
    dict(name='8205A', ref='Q', footprint='Package_SO:TSSOP-8_4.4x3mm_P0.65mm',
         datasheet='https://www.lcsc.com/product-detail/C5148694.html',
         descr='Dual N-MOSFET, common drain, 20 V 6 A, TSSOP-8, for Li-ion protection',
         left=[('4', 'G1', 'input'), ('2', 'S1', 'passive'), ('1', 'D', 'passive')],
         right=[('5', 'G2', 'input'), ('6', 'S2', 'passive'), ('8', 'D', 'passive')],
         hidden=[('3', 'S1', 'passive', '2'), ('7', 'S2', 'passive', '6')]),
]

# ---------------- USB-C input ----------------
title('USB-C: charge + flash', 6, 8)
part('J1', 'Connector:USB_C_Receptacle_USB2.0_16P', 'USB-C', 14, 22,
     {'A1': 'GND', 'A12': 'GND', 'B1': 'GND', 'B12': 'GND', 'SH': 'GND',
      'A4': 'VBUS', 'A9': 'VBUS', 'B4': 'VBUS', 'B9': 'VBUS',
      'A5': 'CC1', 'B5': 'CC2', 'A6': 'USB_DP', 'B6': 'USB_DP', 'A7': 'USB_DM', 'B7': 'USB_DM'},
     'Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12', 'TYPE-C-31-M-12', 'C165948', refdy=28)
R('R1', '5.1k', 28, 14, 'CC1', 'GND')
R('R2', '5.1k', 33, 14, 'CC2', 'GND')
part('U4', 'Power_Protection:USBLC6-2SC6', 'USBLC6-2SC6', 34, 24,
     {1: 'USB_DM', 6: 'USB_DM', 3: 'USB_DP', 4: 'USB_DP', 2: 'GND', 5: 'VBUS'},
     'Package_TO_SOT_SMD:SOT-23-6', 'USBLC6-2SC6', 'C7519', refdy=6)
flag('VBUS', 28, 30)
flag('GND', 33, 30)

# ---------------- charger ----------------
title('LiPo charger, 130 mA (PROG = 10k)', 46, 8)
part('U2', 'Battery_Management:TP4056-42-ESOP8', 'TP4056', 58, 20,
     {4: 'VBUS', 8: 'VBUS', 1: 'GND', 2: 'PROG', 3: 'GND', 9: 'GND', 5: 'VBAT', 7: 'CHRG_N'},
     'Package_SO:SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.3mm', 'TP4056', 'C16581', refdy=9)
C('C1', '10u', 46, 20, 'VBUS', 'GND', C0603)
R('R3', '10k', 68, 26, 'PROG', 'GND')
C('C2', '10u', 72, 20, 'VBAT', 'GND', C0603)
R('R4', '100k', 46, 28, '+3V3', 'CHRG_N')

# ---------------- battery + second protection ----------------
title('Battery connector + second protection', 84, 8)
part('J2', 'Connector:TestPoint', 'BAT+ (red)', 128, 18, {1: 'VBAT'},
     'Connector_Wire:SolderWirePad_1x01_SMD_1.5x3mm')
part('J4', 'Connector:TestPoint', 'BAT- (black)', 134, 18, {1: 'BATT_N'},
     'Connector_Wire:SolderWirePad_1x01_SMD_1.5x3mm')
part('Q2', 'hud:8205A', '8205A', 114, 34, {4: 'OD', 2: 'BATT_N', 3: 'BATT_N', 1: 'FET_D', 8: 'FET_D',
     5: 'OC', 6: 'GND', 7: 'GND'},
     'Package_SO:TSSOP-8_4.4x3mm_P0.65mm', 'HXY 8205A', 'C5148694', refdy=5)
part('U5', 'Battery_Management:DW01A', 'DW01A', 98, 20,
     {5: 'DW_VCC', 6: 'BATT_N', 1: 'OD', 3: 'OC', 2: 'DW_CS'},
     'Package_TO_SOT_SMD:SOT-23-6', 'DW01A', 'C351410', refdy=6)
R('R5', '100', 88, 14, 'VBAT', 'DW_VCC')
C('C3', '100n', 88, 24, 'DW_VCC', 'BATT_N')
R('R6', '1k', 108, 26, 'DW_CS', 'GND')
flag('BATT_N', 122, 28)
flag('DW_VCC', 84, 28)

# ---------------- power path + regulator ----------------
title('Load sharing + 3.3 V regulator', 6, 44)
part('Q3', 'Transistor_FET:AO3401A', 'AO3401A', 14, 56, {1: 'VBUS', 2: 'VSYS', 3: 'VBAT'},
     SOT23, 'AO3401A', 'C15127', refdy=5)
part('D4', 'Device:D_Schottky', 'B5819WS', 24, 52, {2: 'VBUS', 1: 'VSYS'},
     'Diode_SMD:D_SOD-323', 'B5819WS', 'C64886')
R('R7', '100k', 8, 62, 'VBUS', 'GND')
C('C4', '10u', 34, 56, 'VSYS', 'GND', C0603)
flag('VSYS', 40, 60)
part('U3', 'Regulator_Linear:ME6211C33M5', 'ME6211C33', 50, 56,
     {1: 'VSYS', 3: 'VSYS', 2: 'GND', 5: '+3V3'},
     'Package_TO_SOT_SMD:SOT-23-5', 'ME6211C33M5G-N', 'C82942', refdy=6)
C('C5', '1u', 42, 62, 'VSYS', 'GND')
C('C6', '1u', 60, 62, '+3V3', 'GND')

# ---------------- MCU ----------------
title('ESP32-C3-MINI-1 (Bluetooth LE to phone)', 6, 76)
part('U1', 'hud:ESP32-C3-MINI-1', 'ESP32-C3-MINI-1-N4', 34, 94,
     {3: '+3V3', 1: 'GND', 8: 'EN', 23: 'BOOT', 22: 'IO8', 5: 'IO2',
      26: 'USB_DM', 27: 'USB_DP', 30: 'I2S_LRCLK', 31: 'I2S_DIN',
      12: 'VBAT_SENSE', 13: 'LIGHT', 6: 'BTN', 18: 'LED_PWM', 19: 'I2S_BCLK', 
      20: 'SCL', 21: 'SDA', 16: 'CHRG_N'},
     'hud:ESP32-C3-MINI-1', 'ESP32-C3-MINI-1-N4', 'C2838502', refdy=9,
     ds='https://documentation.espressif.com/esp32-c3-mini-1_datasheet_en.pdf')
C('C7', '10u', 8, 84, '+3V3', 'GND', C0603)
C('C8', '100n', 13, 84, '+3V3', 'GND')
R('R8', '10k', 8, 96, '+3V3', 'EN')
C('C9', '1u', 8, 106, 'EN', 'GND')
R('R9', '10k', 13, 96, '+3V3', 'BOOT')
R('R10', '10k', 18, 96, '+3V3', 'IO8')
R('R11', '10k', 18, 106, '+3V3', 'IO2')
part('TP1', 'Connector:TestPoint', 'EN', 54, 104, {1: 'EN'}, 'TestPoint:TestPoint_Pad_D1.0mm')
part('TP2', 'Connector:TestPoint', 'BOOT', 58, 104, {1: 'BOOT'}, 'TestPoint:TestPoint_Pad_D1.0mm')
part('TP5', 'Connector:TestPoint', '3V3', 70, 104, {1: '+3V3'}, 'TestPoint:TestPoint_Pad_D1.0mm')
part('TP6', 'Connector:TestPoint', 'GND', 74, 104, {1: 'GND'}, 'TestPoint:TestPoint_Pad_D1.0mm')

# ---------------- warning outputs ----------------
title('Amber caution bar (the only indicator colour)', 84, 44)
for i, (d, r) in enumerate((('D1', 'R18'), ('D2', 'R19'), ('D3', 'R20'))):
    R(r, '68', 88 + 8 * i, 52, '+3V3', f'LED_A{i + 1}')
    part(d, 'Device:LED', 'Yellow 589nm', 88 + 8 * i, 62, {2: f'LED_A{i + 1}', 1: 'LED_K'},
         'LED_SMD:LED_0603_1608Metric', '19-213/Y2C-CQ2R2L/5T', 'C2986025')
part('Q1', 'Transistor_FET:AO3400A', 'AO3400A', 116, 58, {1: 'LED_PWM', 3: 'LED_K', 2: 'GND'},
     SOT23, 'AO3400A', 'C20917', refdy=5)
R('R21', '100k', 110, 66, 'LED_PWM', 'GND')

# ---------------- audio ----------------
title('Warning sound: I2S amplifier + helmet speaker', 46, 76)
part('U6', 'Audio:MAX98357A', 'MAX98357A', 62, 92,
     {1: 'I2S_DIN', 16: 'I2S_BCLK', 14: 'I2S_LRCLK', 4: 'AMP_SD', 7: 'VSYS', 8: 'VSYS',
      3: 'GND', 11: 'GND', 15: 'GND', 17: 'GND', 9: 'SPK_P', 10: 'SPK_N'},
     'Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm', 'MAX98357AETE+T', 'C910544', refdy=8)
R('R22', '680k', 50, 96, 'VSYS', 'AMP_SD')   # mono mix (L+R)/2 across 3.3-4.2 V, datasheet p.17
C('C12', '10u', 50, 84, 'VSYS', 'GND', C0603)
C('C13', '100n', 55, 84, 'VSYS', 'GND')
part('J5', 'Connector:TestPoint', 'SPK+', 76, 88, {1: 'SPK_P'},
     'Connector_Wire:SolderWirePad_1x01_SMD_1x2mm')
part('J6', 'Connector:TestPoint', 'SPK-', 82, 88, {1: 'SPK_N'},
     'Connector_Wire:SolderWirePad_1x01_SMD_1x2mm')

# ---------------- display, sensors, button ----------------
title('Display pod cable, light sensor, button', 84, 76)
part('J3', 'Connector_Generic_MountingPin:Conn_01x04_MountingPin', 'Display pod cable', 96, 88,
     {1: 'GND', 2: 'OLED_VCC', 3: 'SDA', 4: 'SCL', 'MP': 'GND'},
     'Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal', 'SM04B-SRSS-TB', 'C160404', refdy=5)
R('R12', '4.7k', 104, 86, '+3V3', 'SCL')
R('R13', '4.7k', 109, 86, '+3V3', 'SDA')
R('R14', '220k', 118, 86, 'VBAT', 'VBAT_SENSE')
R('R15', '220k', 118, 96, 'VBAT_SENSE', 'GND')
C('C10', '100n', 124, 96, 'VBAT_SENSE', 'GND')
part('SW1', 'Switch:SW_Push', 'ACK / power', 96, 102, {1: 'BTN', 2: 'GND'},
     'Button_Switch_SMD:SW_Push_1P1T-MP_NO_Horizontal_Alps_SKRTLAE010', 'SKRTLAE010', 'C110293')
part('D5', 'Device:D_Schottky', 'B5819WS', 104, 96, {2: '+3V3', 1: 'OLED_VCC'},
     'Diode_SMD:D_SOD-323', 'B5819WS', 'C64886')
C('C11', '1u', 110, 98, 'OLED_VCC', 'GND')
part('Q4', 'Device:Q_Photo_NPN_CE', 'ALS-PT19', 132, 88, {1: '+3V3', 2: 'LIGHT'},
     'LED_SMD:LED_0603_1608Metric', 'ALS-PT19-315C/L177/TR8', 'C146233', refdy=6)
R('R16', '10k', 138, 93, 'LIGHT', 'GND')
R('R17', '10k', 88, 98, '+3V3', 'BTN')

_LCSC = {'10k': 'C25744', '5.1k': 'C25905', '100k': 'C25741', '220k': 'C25767', '1k': 'C11702',
         '68': 'C25131',  '4.7k': 'C25900', '100': 'C25076', '100n': 'C1525', '1u': 'C52923', '10u': 'C19702'}
for _p in PARTS:
    if _p['ref'][0] in 'RC' and not _p['lcsc']:
        _p['lcsc'] = _LCSC.get(_p['value'], '')
