function M = kingpin_moments(G, side, delta, Fx, Fy, Fz, Mz)
%KINGPIN_MOMENTS  Moments of the tyre forces about the kingpin axis (exact).
%
%   M = KINGPIN_MOMENTS(G, side, delta, Fx, Fy, Fz, Mz)
%     G      kingpin geometry from KINGPIN_GEOMETRY
%     side   'L' or 'R'
%     delta  road-wheel angle [rad]          (n x 1)
%     Fx     longitudinal tyre force, tyre axes, + = traction [N]
%     Fy     lateral tyre force, tyre axes, + = to the left  [N]
%     Fz     vertical load, + = ground pushes up            [N]
%     Mz     tyre self-aligning moment about the contact normal [N m]
%
%   This is the exact rigid-body counterpart of paper §3.1-3.4: each force
%   is applied at the contact point, which is rotated about the (fixed)
%   kingpin axis by the steer angle using Rodrigues' formula, and its moment
%   about the axis is   M_KP = u . (r x F)   (+ u_z * Mz for the tyre moment).
%   The vertical-force term therefore contains the full caster/KPI
%   "jacking" effect, and the lateral/longitudinal terms the trail and scrub
%   radius lever arms, at every steer angle and for both turn directions.
%
%   Because the steering trapezoid is modelled in its XY projection, the
%   equivalent moment that the planar linkage must react about Z is
%   M_Z = M_KP / u_z = M_KP / cos(beta_ZiKP).
%   (The paper multiplies by cos(beta_ZiKP), eqs 26/29/33/37/41/45; the
%    difference is ~1-2 % for typical geometry.  See README.)
%
%   Output M (n x 1 fields, N m, + = CCW about +z, i.e. towards LEFT steer):
%     V, t, l, tyre   contributions: vertical, longitudinal, lateral, tyre Mz
%     KP              total about the kingpin axis
%     Z               planar equivalent about Z (input to STEERING_LOADS)
%     r               contact point relative to KP ground point (n x 3)

delta = delta(:);  Fx = Fx(:);  Fy = Fy(:);  Fz = Fz(:);  Mz = Mz(:);
switch upper(side)
    case 'L', u = G.uL;  r0 = G.rL0;
    case 'R', u = G.uR;  r0 = G.rR0;
    otherwise, error('kingpin_moments:side', 'side must be ''L'' or ''R''.');
end

c = cos(delta);  s = sin(delta);
uxr0 = cross(u, r0);
r = r0.*c + uxr0.*s + (u*(u*r0')).*(1 - c);      % Rodrigues rotation, n x 3

FV = [zeros(size(Fz)), zeros(size(Fz)), Fz];
Ft = [Fx.*c, Fx.*s, zeros(size(Fx))];
Fl = [-Fy.*s, Fy.*c, zeros(size(Fy))];

M.V    = cross(r, FV, 2)*u';
M.t    = cross(r, Ft, 2)*u';
M.l    = cross(r, Fl, 2)*u';
M.tyre = u(3)*Mz;
M.KP   = M.V + M.t + M.l + M.tyre;
M.Z    = M.KP / u(3);
M.r    = r;
end
