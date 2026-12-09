// MOTO360 helmet HUD - see-through optics pod. Proposed concept, unvalidated.
// OLED -> plano-convex lens -> 50/50 beamsplitter cube in front of the eye.
// Units: mm. X = optical axis from the OLED toward the cube. The rider looks
// through the cube along Y (eye on the -Y side, road on the +Y side). +Z is up,
// toward the mounting foot that sticks to the helmet above the visor opening.
//
// part = "body" | "nose" | "cap" | "assembly" | "exploded" | "check"
part = "assembly";
$fn = 48;

// ---- sourced parts (see ../datasheet-notes) ----
OLED_PCB = [14.85, 16.6];        // Raystar REA006432A board (y, z), +/-0.5
OLED_T = 2.36;                   // board + glass, +/-0.3
GLASS = [14.5, 11.6, 1.26];      // glass panel (y, z, thickness)
GLASS_TOP = 3.0;                 // glass top edge below the board's header edge
AA_TOP = 7.30;                   // active-area centre below the header edge
LENS_D = 12.7; LENS_CT = 3.2; LENS_ET = 1.8; LENS_R = 15.5;   // Thorlabs LA1289, f = 29.9
CUBE = 12.7;                     // 50R/50T K9 cube beamsplitter
D_OLED_LENS = 27.36;             // emitting surface to lens plano face: image at 2 m (26.93 = 1 m)

// ---- pod parameters ----
CLR = 0.2; WALL = 1.4;
X_GLASS = 0.5;                                   // glass front face; emitting surface taken at x = 0
X_PCB_FRONT = X_GLASS - GLASS[2];                // board front face
X_PCB_BACK = X_GLASS - OLED_T;
X_REAR = -6.0;                                   // open rear of the body (solder joints + cable)
X_LENS = D_OLED_LENS;                            // lens plano face
X_BODY_END = X_LENS + LENS_ET;                   // lens edge sits in a counterbore
X_RING = X_BODY_END + 1.2;                       // retaining ring in the nose
X_CUBE = X_LENS + LENS_CT + 0.8;                 // cube entry face
Z_PCB_TOP = AA_TOP; Z_PCB_BOT = AA_TOP - OLED_PCB[1];
Z_GLASS_TOP = Z_PCB_TOP - GLASS_TOP; Z_GLASS_BOT = Z_GLASS_TOP - GLASS[1];
HY = OLED_PCB[0] / 2 + 0.25 + CLR;               // half inner width at the OLED (incl. +tolerance)
LH = LENS_D / 2 + 1.6;                           // half outer size at the lens end

module box(x0, y0, z0, x1, y1, z1) { translate([x0, y0, z0]) cube([x1 - x0, y1 - y0, z1 - z0]); }
module rsec(x, hy, z0, z1, r = 1.2) {            // thin rounded rectangle slice at x
    translate([x, 0, 0]) rotate([0, 90, 0]) linear_extrude(0.01)
        translate([-(z0 + z1) / 2, 0]) offset(r) square([z1 - z0 - 2 * r, 2 * hy - 2 * r], center = true);
}

module body_outer() {
    hull() { rsec(X_REAR, HY + WALL, Z_PCB_BOT - 0.45 - WALL, Z_PCB_TOP + 0.45 + WALL); rsec(X_GLASS + 1, HY + WALL, Z_PCB_BOT - 0.45 - WALL, Z_PCB_TOP + 0.45 + WALL); }
    hull() { rsec(X_GLASS + 1, HY + WALL, Z_PCB_BOT - 0.45 - WALL, Z_PCB_TOP + 0.45 + WALL); rsec(X_LENS - 5, LH, -LH, LH); }
    hull() { rsec(X_LENS - 5, LH, -LH, LH); rsec(X_BODY_END, LH, -LH, LH); }
}
module body_inner() {
    // board bay, open at the rear
    box(X_REAR - 1, -HY, Z_PCB_BOT - 0.45, X_PCB_FRONT, HY, Z_PCB_TOP + 0.45);
    // glass frame: the board stops against it
    box(X_PCB_FRONT - 0.01, -GLASS[0] / 2 - 0.3, Z_GLASS_BOT - 0.3, X_GLASS + 0.6, GLASS[0] / 2 + 0.3, Z_GLASS_TOP + 0.3);
    // light tunnel, tapering to the lens aperture
    hull() {
        box(X_GLASS + 0.59, -GLASS[0] / 2 - 0.3, Z_GLASS_BOT - 0.3, X_GLASS + 0.6, GLASS[0] / 2 + 0.3, Z_GLASS_TOP + 0.3);
        translate([X_LENS - 1.0, 0, 0]) rotate([0, 90, 0]) cylinder(d = LENS_D - 1.4, h = 0.01);
    }
    translate([X_LENS - 1.01, 0, 0]) rotate([0, 90, 0]) cylinder(d = LENS_D - 1.4, h = 1.1);
    // lens counterbore
    translate([X_LENS, 0, 0]) rotate([0, 90, 0]) cylinder(d = LENS_D + 2 * CLR, h = LENS_ET + 1);
}

FOOT = [24, 16, 2.0]; FOOT_Z = Z_PCB_TOP + 0.45 + WALL + 3.0;   // 3 mm breakaway gap
module mount() {
    // foot for a Dual Lock pad, carried on two thin pillars that snap under load
    translate([X_REAR + 1, -FOOT[1] / 2, FOOT_Z]) hull() {
        for (x = [1.5, FOOT[0] - 1.5], y = [1.5, FOOT[1] - 1.5]) translate([x, y, 0]) cylinder(r = 1.5, h = FOOT[2]);
    }
    for (x = [X_REAR + 6, X_REAR + 19]) box(x - 1.0, -1.0, Z_PCB_TOP + 0.45 + WALL - 0.3, x + 1.0, 1.0, FOOT_Z + 0.1);
}

module body() {
    difference() { union() { body_outer(); mount(); } body_inner(); }
}

// rear cap: closes the board bay, holds the board against the glass frame, lets the cable out
module cap() {
    difference() {
        union() {
            hull() { rsec(X_REAR - WALL, HY + WALL, Z_PCB_BOT - 0.45 - WALL, Z_PCB_TOP + 0.45 + WALL); rsec(X_REAR, HY + WALL, Z_PCB_BOT - 0.45 - WALL, Z_PCB_TOP + 0.45 + WALL); }
            // plug
            box(X_REAR - 0.01, -HY + 0.15, Z_PCB_BOT - 0.3, X_REAR + 1.5, HY - 0.15, Z_PCB_TOP + 0.3);
            // two posts that press on the bare lower corners of the board
            for (y = [-HY + 0.4, HY - 2.0]) box(X_REAR, y, Z_PCB_BOT - 0.2, X_PCB_BACK - 0.35, y + 1.6, Z_PCB_BOT + 1.8);   // 0.35 gap takes a foam pad
        }
        // hollow the plug
        box(X_REAR - 0.02, -HY + 1.2, Z_PCB_BOT + 2.2, X_REAR + 2, HY - 1.2, Z_PCB_TOP - 0.8);
        // cable slot at the header edge
        box(X_REAR - WALL - 1, -3.2, Z_PCB_TOP - 2.6, X_REAR + 2, 3.2, Z_PCB_TOP + 0.2);
    }
}

// nose: sleeve over the lens end, retaining ring, and a fork that grips the cube top and bottom
SLEEVE = 5.0; NW = 1.2;
module nose() {
    ch = CUBE / 2 + CLR;
    difference() {
        union() {
            // sleeve + ring
            hull() { rsec(X_BODY_END - SLEEVE, LH + CLR + NW, -LH - CLR - NW, LH + CLR + NW); rsec(X_RING, LH + CLR + NW, -LH - CLR - NW, LH + CLR + NW); }
            // fork plates above and below the cube, with end lips
            for (s = [-1, 1]) {
                z0 = s > 0 ? ch : -ch - 1.6; z1 = z0 + 1.6;
                box(X_RING - 0.01, -LH - CLR - NW, z0, X_CUBE + CUBE + 1.0, LH + CLR + NW, z1);
                box(X_CUBE + CUBE + CLR, -LH - CLR - NW, s > 0 ? ch - 1.0 : -ch, X_CUBE + CUBE + 1.0, LH + CLR + NW, s > 0 ? ch + 0.01 : -ch + 1.0);
            }
        }
        // socket for the body end
        hull() { rsec(X_BODY_END - SLEEVE - 1, LH + CLR, -LH - CLR, LH + CLR); rsec(X_BODY_END + CLR, LH + CLR, -LH - CLR, LH + CLR); }
        // light path through the ring (clears the lens dome)
        // conical so it clears the dome everywhere and stops the lens after about 0.2 mm of travel
        translate([X_BODY_END - 0.01, 0, 0]) rotate([0, 90, 0]) cylinder(d1 = LENS_D + 0.2, d2 = LENS_D - 2.3, h = X_RING - X_BODY_END + 0.02);
    }
}

// ---------------- contents (maximum-tolerance envelopes) ----------------
module oled() {
    box(X_PCB_BACK - 0.3, -OLED_PCB[0] / 2 - 0.25, Z_PCB_BOT - 0.25, X_PCB_FRONT, OLED_PCB[0] / 2 + 0.25, Z_PCB_TOP + 0.25);
    box(X_PCB_FRONT, -GLASS[0] / 2 - 0.1, Z_GLASS_BOT - 0.1, X_GLASS, GLASS[0] / 2 + 0.1, Z_GLASS_TOP + 0.1);
}
module lens() {
    translate([X_LENS, 0, 0]) rotate([0, 90, 0]) intersection() {
        cylinder(d = LENS_D, h = LENS_CT);
        translate([0, 0, LENS_CT - LENS_R]) sphere(r = LENS_R, $fn = 96);
    }
}
module cube_bs() { box(X_CUBE, -CUBE / 2, -CUBE / 2, X_CUBE + CUBE, CUBE / 2, CUBE / 2); }
module contents() { oled(); lens(); cube_bs(); }
module shell() { body(); cap(); nose(); }

echo(pod_length = X_CUBE + CUBE + 1.0 - (X_REAR - WALL), pod_section = [2 * (HY + WALL), OLED_PCB[1] + 0.9 + 2 * WALL]);

if (part == "body") body();
else if (part == "nose") nose();
else if (part == "cap") cap();
else if (part == "check") intersection() { shell(); contents(); }
else if (part == "exploded") {
    color("#2b2f36") body();
    translate([-12, 0, 0]) color("#2b2f36") cap();
    translate([-6, 0, 0]) color("#101418") oled();
    translate([10, 0, 0]) color("#bfe3ff", 0.6) lens();
    translate([18, 0, 0]) color("#3a3f47") nose();
    translate([28, 0, 0]) color("#d8f0ff", 0.5) cube_bs();
} else {
    color("#2b2f36") body();
    color("#2b2f36") cap();
    color("#3a3f47") nose();
    color("#101418") oled();
    color("#bfe3ff", 0.6) lens();
    color("#d8f0ff", 0.5) cube_bs();
}
