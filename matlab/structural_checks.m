function C = structural_checks(P, R)
%STRUCTURAL_CHECKS  Strength / stability checks of the steering members.
%
%   C = STRUCTURAL_CHECKS(P, R) uses the peak loads of a manoeuvre R
%   (SIMULATE_MANEUVER) multiplied by P.str.loadFactor and checks:
%     - tie rods: axial stress (yield) and Euler buckling in compression
%     - steering column: torsional shear stress (von Mises, tau_y = Sy/sqrt3)
%     - steering-wheel torque against P.design.TswMax
%   Returns a structure with the peak loads, stresses and safety factors.

LF = P.str.loadFactor;
tr = P.str.tieRod;  col = P.str.column;
ls = P.steer.ls;

% ---- tie rods -----------------------------------------------------------
T  = [R.S.TL; R.S.TR];
C.tieRod.Tmax_tension     = max([T; 0]);
C.tieRod.Tmax_compression = max([-T; 0]);
di = tr.D - 2*tr.t;
Atr = pi/4*(tr.D^2 - di^2);
Itr = pi/64*(tr.D^4 - di^4);
C.tieRod.area   = Atr;
C.tieRod.sigma  = LF*max(abs(T))/Atr;
C.tieRod.SFyield = tr.Sy/C.tieRod.sigma;
C.tieRod.Pcr    = pi^2*tr.E*Itr/(tr.Kcol*ls)^2;
C.tieRod.SFbuckling = C.tieRod.Pcr/max(LF*C.tieRod.Tmax_compression, eps);
C.tieRod.length = ls;

% ---- rack ---------------------------------------------------------------
C.rack.Fmax = max(abs(R.S.Frack));
C.rack.FmaxL = max(abs(R.S.FrL));
C.rack.FmaxR = max(abs(R.S.FrR));

% ---- steering column (torsion) ------------------------------------------
Tsw = max(abs(R.S.Tsw));
dc = col.D - 2*col.t;
J  = pi/32*(col.D^4 - dc^4);
C.column.tau = LF*Tsw*(col.D/2)/J;
C.column.SF  = (col.Sy/sqrt(3))/C.column.tau;

% ---- driver effort ------------------------------------------------------
C.Tsw_max = Tsw;
C.Tsw_ok  = Tsw <= P.design.TswMax;

C.pass = C.tieRod.SFyield >= P.str.SFmin && ...
         C.tieRod.SFbuckling >= P.str.SFmin && ...
         C.column.SF >= P.str.SFmin && C.Tsw_ok;
end
