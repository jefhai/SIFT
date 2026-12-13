#pragma once
// Sift scene ABI 1. Lengths in metres, angles in radians, Y up.
// Rotation is Ry(yaw) * Rx(pitch). The lip points along local +Z.
struct Pose { float x, y, z, pitch, yaw; int slats; };
struct Grain { float x, y, z, r; };
static_assert(sizeof(Grain)==16 && sizeof(Pose)==24, "Sift ABI");
