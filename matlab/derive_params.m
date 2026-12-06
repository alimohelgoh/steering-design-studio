function P = derive_params(P)
%DERIVE_PARAMS  Compute derived geometry from the primary design parameters.
%   Call again after changing any primary field of P.

v = P.veh;
P.veh.lf = (1 - v.wf) * v.L;     % CG to front axle [m]
P.veh.lr = v.wf * v.L;           % CG to rear axle  [m]

% Kingpin geometry at the ground (paper eqs 15, 16, 23)
P.kpg = kingpin_geometry(P.kp);

% Distance between kingpin-axis ground penetration points (paper Fig. 3)
P.steer.b0    = v.tf - 2*P.kpg.rs;
P.steer.gamma = deg2rad(P.steer.gamma_deg);
P.steer.rp    = P.steer.Dp/2;

% Tie-rod length from the straight-ahead position (corrected paper eq. 1/8)
S = P.steer;
switch lower(S.layout)
    case 'rear'
        P.steer.ls = hypot(S.b0/2 - S.h/2 - S.p*sin(S.gamma), S.d - S.p*cos(S.gamma));
    case 'front'
        P.steer.ls = hypot(S.b0/2 - S.h/2 + S.p*sin(S.gamma), S.d - S.p*cos(S.gamma));
    otherwise
        error('derive_params:layout', 'P.steer.layout must be ''rear'' or ''front''.');
end

% Sign linking rack travel to steering-wheel angle such that a positive
% steering-wheel angle produces a LEFT turn (positive road-wheel angle).
%   u = rackSign * rp * theta_sw
K = steering_kinematics(P, 1e-4);      % small positive rack travel (+y)
P.steer.rackSign = sign(K.dL);         % +1 if +u steers left, else -1
end
