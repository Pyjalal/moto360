// Tones through the MAX98357A (I2S, 16 kHz).
#pragma once

namespace beeper {

void begin();
void playCaution();      // two short 2 kHz beeps
void playUnavailable();  // one low 400 Hz tone
void stop();             // cut the tone that is playing
void end();

}  // namespace beeper
