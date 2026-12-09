// MOTO360 helmet HUD casing - proposed concept, unvalidated.
// Units: mm. Board frame: x along the length (USB at x = 0, antenna at x = 52),
// by = board y (0 = edge facing up toward the rider's eye). SCAD Y = BH - by.
// Z = 0 is the mounting face (stuck to the chin bar); the lid faces the rider.
//
// Main unit: board, battery, amber bar. The see-through display is the separate optics pod (hud_pod.scad),
// joined by a 4-wire cable.
// part = "base" | "lid" | "lightbar" | "button" | "assembly" | "exploded" | "check"
part = "assembly";
$fn = 48;

// ---- sourced part sizes (see ../datasheet-notes) ----
BW = 58; BH = 20; BT = 1.6; BR = 1.5;        // PCB
CELL = [33.0, 21.0, 5.4];                      // 502030 LiPo, worst case after cycling
CELL_POCKET = [33.5, 21.5, 5.8];
CABLE_X = 24.0;                                // display-pod cable connector (JST SH 4-pin) on the by = 0 edge
SH = [6.0, 4.25, 2.95];                        // SM04B-SRSS-TB body: width, depth, height
USB = [7.3, 8.94, 3.26];                       // HRO TYPE-C-31-M-12 shell (depth, width, height)
USB_X0 = -0.5; USB_BYC = 10.0;
ESP = [16.6, 13.2, 2.4];                       // ESP32-C3-MINI-1
ESP_X0 = 41.4; ESP_BYC = 10.0;
LED_X = [4.0, 10.2, 15.5]; LED_BY = 1.5;       // amber LEDs
SENSOR_X = 7.1;                                // ambient light sensor, same row
SW_X = 14.5;                                   // side button, on the by = 20 edge

// ---- casing parameters ----
CLR = 0.3;            // fit clearance on every pocket
WALL = 1.6; FLOOR = 1.2; LID = 1.2;
GAP = 1.0;            // between cell and PCB underside (trimmed pins, Kapton)
TOP_CLR = USB[2] + 0.45;                           // tallest part above the PCB (USB-C shell) + margin
FILLET = 2.0;

IX0 = -CLR;  IX1 = BW + CLR;                              // inner cavity, x
IY0 = -(CELL_POCKET[1] - BH) / 2; IY1 = BH - IY0;         // inner cavity, Y (cell is wider than the PCB)
Z_CELL = FLOOR;
Z_PCB = FLOOR + CELL_POCKET[2] + GAP;                     // PCB underside
Z_TOP_IN = Z_PCB + BT + TOP_CLR;                          // inner ceiling
Z_TOP = Z_TOP_IN + LID;
OX0 = IX0 - WALL; OX1 = IX1 + WALL; OY0 = IY0 - WALL; OY1 = IY1 + WALL;

function Y(by) = BH - by;
echo(outer_size = [OX1 - OX0, OY1 - OY0, Z_TOP]);

module rbox(x0, y0, z0, x1, y1, z1, r) {
    hull() for (x = [x0 + r, x1 - r], y = [y0 + r, y1 - r], z = [z0 + r, z1 - r])
        translate([x, y, z]) sphere(r);
}
module box(x0, y0, z0, x1, y1, z1) { translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]); }

// ---------------- shell ----------------
module outer() { rbox(OX0, OY0, 0, OX1, OY1, Z_TOP, FILLET); }

LIP = 1.4;            // lid skirt depth
LIP_T = 0.9;
Z_SPLIT = Z_TOP_IN;   // base walls run to the inner ceiling; the lid is the top plate + skirt

module cavity() {
    box(IX0, IY0, Z_CELL, IX1, IY1, Z_TOP_IN);
}

CELL_END = 0.6 + CELL_POCKET[0];      // x where the battery bay ends
module pcb_supports() {
    // The cell fills the full width under x < CELL_END, so the PCB is carried at its two ends.
    // Module end: side rails under the board edges, with upstands that locate the board sideways.
    for (side = [0, 1]) {
        yw = side ? IY1 : IY0;                         // wall
        ye = side ? Y(0) : Y(BH);                      // board edge
        s = side ? -1 : 1;
        box(CELL_END + 0.6, min(yw, ye + s * 0.9), Z_CELL, IX1, max(yw, ye + s * 0.9), Z_PCB);
        box(CELL_END + 0.6, min(yw, ye - s * CLR), Z_CELL, IX1, max(yw, ye - s * CLR), Z_PCB + BT);
    }
    // shelf under the antenna tip
    box(BW - 2.5, IY0, Z_CELL, IX1, IY1, Z_PCB);
    // USB end: chamfered lip on the end wall, clear of the cell
    hull() {
        box(IX0, IY0, Z_PCB - 0.5, 0.45, IY1, Z_PCB);
        box(IX0, IY0, Z_PCB - 1.3, IX0 + 0.05, IY1, Z_PCB);
    }
    // cell stops
    for (y = [IY0, IY1 - 4]) box(CELL_END + 0.6, y, Z_CELL, CELL_END + 1.8, y + 4, Z_CELL + 3.0);
}

module usb_opening() {
    zc = Z_PCB + BT + USB[2] / 2;
    // through hole for the receptacle shell
    hull() for (dy = [-1, 1])
        translate([OX0 - 1, Y(USB_BYC) + dy * (USB[1] / 2 - USB[2] / 2), zc])
            rotate([0, 90, 0]) cylinder(r = USB[2] / 2 + CLR, h = WALL + 2);
    // recess for the plug overmould (12.4 x 6.6 max per USB-C spec)
    hull() for (dy = [-1, 1])
        translate([OX0 - 1, Y(USB_BYC) + dy * (12.6 / 2 - 3.3), zc])
            rotate([0, 90, 0]) cylinder(r = 3.4, h = 1 + WALL - 0.7);
}

BTN_W = 6.0; BTN_H = 2.6;
module button_opening() {
    zc = Z_PCB + BT + 0.9;
    box(SW_X - BTN_W / 2, OY0 - 1, zc - BTN_H / 2, SW_X + BTN_W / 2, IY0 + 1.5, zc + BTN_H / 2);
}

BAR_X0 = LED_X[0] - 2.2; BAR_X1 = LED_X[2] + 1.9; BAR_BY0 = 0.2; BAR_BY1 = 2.8;
module lid_openings() {
    // amber light bar slot
    box(BAR_X0, Y(BAR_BY1), Z_TOP_IN - 1, BAR_X1, Y(BAR_BY0), Z_TOP + 1);
}

// U-notch in the long wall for the display-pod cable plug, open to the lid so the cable drops in
module cable_notch() {
    box(CABLE_X - 3.6, IY1 - 0.5, Z_PCB + BT - 0.2, CABLE_X + 3.6, OY1 + 1, Z_TOP_IN + 0.1);
}
// second, narrower notch for the speaker lead (wire pads on the board at x = 39.9)
SPK_X = 39.9;
module speaker_hole() {
    box(SPK_X - 1.5, IY1 - 0.5, Z_PCB + BT + 0.6, SPK_X + 1.5, OY1 + 1, Z_TOP_IN + 0.1);
}

module base() {
    difference() {
        union() {
            difference() {
                intersection() { outer(); box(OX0 - 1, OY0 - 1, -1, OX1 + 1, OY1 + 1, Z_SPLIT); }
                cavity();
            }
            pcb_supports();
        }
        usb_opening();
        button_opening();
        cable_notch();
        speaker_hole();
        // snap sockets for the lid
        for (x = [10, 46], y = [IY0, IY1])
            translate([x, y, Z_TOP_IN - LIP / 2]) sphere(0.45);
    }
}

module lid() {
    difference() {
        union() {
            intersection() { outer(); box(OX0 - 1, OY0 - 1, Z_SPLIT, OX1 + 1, OY1 + 1, Z_TOP + 1); }
            // skirt tabs: clear of the cable notch and the USB shell
            for (xr = [[3, 15], [38, 54]], side = [0, 1]) {
                y0 = side ? IY1 - 0.15 - LIP_T : IY0 + 0.15;
                box(xr[0], y0, Z_TOP_IN - LIP, xr[1], y0 + LIP_T, Z_TOP_IN + 0.01);
            }
            for (x = [10, 46], y = [IY0 + 0.15, IY1 - 0.15])
                translate([x, y, Z_TOP_IN - LIP / 2]) sphere(0.4);
        }
        lid_openings();
    }
}


// clear/translucent light guide over the three amber LEDs and the light sensor
module lightbar() {
    g = 0.15;
    // stem through the lid, down to just above the LEDs
    box(BAR_X0 + g, Y(BAR_BY1) + g, Z_PCB + BT + 1.3, BAR_X1 - g, Y(BAR_BY0) - g, Z_TOP + 0.4);
    // retaining flange under the lid
    box(BAR_X0 - 0.8, Y(BAR_BY1) - 0.8, Z_TOP_IN - 0.8, BAR_X1 + 0.4, Y(BAR_BY0) + 0.5, Z_TOP_IN);
}

// button cap: plunger through the wall with an inner flange
module button() {
    zc = Z_PCB + BT + 0.9; g = 0.2;
    box(SW_X - BTN_W / 2 + g, OY0 - 0.6, zc - BTN_H / 2 + g, SW_X + BTN_W / 2 - g, IY0 + 0.05, zc + BTN_H / 2 - g);
    box(SW_X - BTN_W / 2 - 0.8, IY0 + 0.05, zc - BTN_H / 2 - 0.5, SW_X + BTN_W / 2 + 0.8, IY0 + 0.6, zc + BTN_H / 2 + 0.5);
}

// ---------------- contents (worst-case envelopes) ----------------
module pcb() {
    translate([0, 0, Z_PCB]) linear_extrude(BT) offset(BR) offset(-BR) square([BW, BH]);
}
module cell() { box(0.85, Y(BH / 2) - CELL[1] / 2, Z_CELL, 0.85 + CELL[0], Y(BH / 2) + CELL[1] / 2, Z_CELL + CELL[2]); }
module usb() {
    // shell with its real rounded ends
    hull() for (dy = [-1, 1])
        translate([USB_X0, Y(USB_BYC) + dy * (USB[1] / 2 - USB[2] / 2), Z_PCB + BT + USB[2] / 2])
            rotate([0, 90, 0]) cylinder(r = USB[2] / 2, h = USB[0]);
}
module esp() { box(ESP_X0, Y(ESP_BYC) - ESP[1] / 2, Z_PCB + BT, ESP_X0 + ESP[0], Y(ESP_BYC) + ESP[1] / 2, Z_PCB + BT + ESP[2]); }
module cable_conn() {
    // JST SH header + mated plug, mouth at the by = 0 edge
    box(CABLE_X - SH[0] / 2, Y(SH[1]), Z_PCB + BT, CABLE_X + SH[0] / 2, Y(0) + 0.6, Z_PCB + BT + SH[2]);
}
module parts_low() {
    box(0.5, Y(BH) + 0.4, Z_PCB + BT, 41, Y(4.4), Z_PCB + BT + 1.8);     // ICs and passives <= 1.8 mm
    box(0.5, Y(4.4), Z_PCB + BT, 18, Y(0) - 0.4, Z_PCB + BT + 0.9);      // LED row <= 0.9 mm
}
module contents() { pcb(); cell(); usb(); esp(); cable_conn(); parts_low(); }

module shell() { base(); lid(); lightbar(); button(); }

if (part == "base") base();
else if (part == "lid") lid();
else if (part == "lightbar") lightbar();
else if (part == "button") button();
else if (part == "check") intersection() { shell(); translate([0, 0, 0.02]) contents(); }   // 0.02 lift: resting faces do not count
else if (part == "exploded") {
    color("#2b2f36") base();
    translate([0, 0, 14]) color("#1f7a3a") pcb();
    translate([0, 0, 14]) color("#c9c9c9") { usb(); esp(); }
    translate([0, 0, 14]) color("#e8e2d0") cable_conn();
    translate([0, 0, 5]) color("#9aa3ad") cell();
    translate([0, 0, 30]) color("#2b2f36") lid();
    translate([0, 0, 38]) color("#ffb000", 0.8) lightbar();
    translate([0, -8, 0]) color("#3a3f47") button();
} else {
    color("#2b2f36") base();
    color("#1f7a3a") pcb();
    color("#c9c9c9") { usb(); esp(); }
    color("#e8e2d0") cable_conn();
    color("#9aa3ad") cell();
    %lid();
    color("#ffb000", 0.8) lightbar();
    color("#3a3f47") button();
}
