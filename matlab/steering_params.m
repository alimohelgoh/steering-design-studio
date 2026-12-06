function P = steering_params()
%STEERING_PARAMS  Default design parameters for a Formula Student steering system.
%
%   P = STEERING_PARAMS() returns a structure with every input needed by the
%   steering-system design model (vehicle, steering trapezoid, kingpin
%   geometry, tyre, manoeuvre, structural members and design targets).
%
%   The model follows Drakulic et al., "Development of mathematical model for
%   design of vehicle steering system", IOP Conf. Ser.: Mater. Sci. Eng. 1271
%   (2022) 012009.  The paper does not publish the "Road Arrow" numerical
%   data, so the values below are REPRESENTATIVE Formula Student values.
%   Replace them with your own vehicle data before using results for design.
%
%   Units: SI throughout (m, kg, N, s, rad) unless a field name ends in _deg.
%
%   Coordinate system (ISO 8855): x forward, y left, z up.
%   Positive steering-wheel angle / road-wheel angle = turn to the LEFT.

%% ---------------------------------------------------------------- Vehicle
P.veh.m       = 290;      % total mass incl. driver                 [kg]
P.veh.Iz      = 120;      % yaw moment of inertia                   [kg m^2]
P.veh.L       = 1.550;    % wheelbase                               [m]
P.veh.wf      = 0.47;     % static front weight fraction            [-]
P.veh.h       = 0.300;    % CG height                               [m]
P.veh.tf      = 1.220;    % front track (tyre contact centres)      [m]
P.veh.tr      = 1.180;    % rear track                              [m]
P.veh.hrcf    = 0.030;    % front roll-centre height                [m]
P.veh.hrcr    = 0.050;    % rear roll-centre height                 [m]
P.veh.chi_f   = 0.52;     % front share of total roll stiffness     [-]
P.veh.ClA     = 0.0;      % downforce coefficient x area (0 = no aero) [m^2]
P.veh.aeroBal = 0.45;     % front share of downforce                [-]
P.veh.CdA     = 1.1;      % drag coefficient x area                 [m^2]
P.veh.rho     = 1.20;     % air density                             [kg/m^3]
P.veh.f_rr    = 0.015;    % rolling-resistance coefficient          [-]
P.veh.tau_lt  = 0.08;     % load-transfer (roll) time constant      [s]
P.veh.g       = 9.81;     % gravity                                 [m/s^2]
P.veh.drive   = 'RWD';    % 'RWD' or 'AWD'
P.veh.awdFront= 0.0;      % front share of tractive force if AWD    [-]

%% ------------------------------------------- Steering trapezoid (paper §2)
% Layout: 'rear'  -> rack BEHIND the front axle (paper Fig. 1, eqs 1-7)
%         'front' -> rack AHEAD of the front axle (paper Fig. 2, eqs 8-14)
P.steer.layout    = 'rear';
P.steer.p         = 0.070;   % steering-arm length (hub)             [m]
P.steer.gamma_deg = 14.0;    % steering-arm angle to x-axis (gamma)  [deg]
                             %   rear layout : measured INBOARD
                             %   front layout: measured OUTBOARD
P.steer.d         = 0.085;   % axle-to-rack distance (plan view)     [m]
P.steer.h         = 0.420;   % rack length between inner joints (h)  [m]
P.steer.Dp        = 0.024;   % pinion pitch diameter (Dzzl)          [m]
P.steer.eta       = 1.00;    % rack & pinion efficiency (paper: 1.0) [-]
P.steer.rackTravelMax = 0.030; % rack travel to the steering stop, each side [m]

%% ------------------------------------------- Kingpin / wheel (paper §3.1)
P.kp.r          = 0.235;   % static wheel radius (r)                 [m]
P.kp.kpi_deg    = 6.0;     % kingpin inclination (lambda)            [deg]
P.kp.caster_deg = 6.0;     % caster angle (upsilon)                  [deg]
P.kp.dx         = 0.000;   % wheel-centre to KP axis along x (hub)   [m]
P.kp.dy         = 0.055;   % wheel-centre to KP axis along y (hub)   [m]
P.kp.camber_f_deg = -1.0;  % static camber, front (neg = top inboard)[deg]
P.kp.camber_r_deg = -1.0;  % static camber, rear                     [deg]

%% --------------------------------------------- Tyre (paper §3.5, MF 5.2)
P.tyreFront = tyre_default();
P.tyreRear  = tyre_default();

%% -------------------------------------------- Manoeuvre (paper §4, Fig 13)
P.man.V        = 50/3.6;   % constant forward speed                  [m/s]
P.man.type     = 'paper';  % 'paper' | 'sine' | 'ramp'
P.man.amp_deg  = -70;      % steering-wheel amplitude (neg = RIGHT, as in paper) [deg]
P.man.tRise    = 1.30;     % ramp-up time                            [s]
P.man.tHold    = 0.30;     % hold time at amplitude                  [s]
P.man.tFall    = 1.20;     % return time                             [s]
P.man.freq     = 0.5;      % frequency for 'sine'                    [Hz]
P.man.tEnd     = 3.0;      % simulation end time                     [s]
P.man.dt       = 0.005;    % output sample time                      [s]

%% ------------------------------------------- Structural members (checks)
% Tie rod: round tube, pinned-pinned column
P.str.tieRod.D       = 0.015875;  % outer diameter (5/8 in)          [m]
P.str.tieRod.t       = 0.00124;   % wall thickness (0.049 in)        [m]
P.str.tieRod.E       = 205e9;     % Young's modulus (AISI 4130)      [Pa]
P.str.tieRod.Sy      = 460e6;     % yield strength (4130 normalised) [Pa]
P.str.tieRod.Kcol    = 1.0;       % effective-length factor          [-]
% Steering column: round tube in torsion
P.str.column.D       = 0.019050;  % outer diameter (3/4 in)          [m]
P.str.column.t       = 0.00165;   % wall thickness (0.065 in)        [m]
P.str.column.Sy      = 460e6;     % yield strength                   [Pa]
% Design load factor applied to manoeuvre peaks (kerb strike, misuse)
P.str.loadFactor     = 2.0;       % [-]
P.str.SFmin          = 1.5;       % minimum acceptable safety factor [-]

%% ----------------------------------------------------- Design targets
P.design.TswMax          = 20;    % max acceptable steering-wheel torque [N m]
P.design.ackermannTarget = 100;   % target % Ackermann for optimiser     [%]
P.design.outerMax_deg    = 25;    % outer-wheel range for Ackermann study [deg]
P.design.turnRadiusMax   = 4.5;   % max acceptable kerb-to-kerb outer radius [m]

%% ------------------------------------------------- Derived quantities
P = derive_params(P);
end

% =========================================================================
function T = tyre_default()
% Representative Magic Formula 5.2 coefficients (pure side slip) for a
% 13-inch Formula Student slick.  The Mz coefficients were fitted to the
% aligning-torque curves of the Continental C16 tyre shown in Fig. 14 of
% the paper (digitised, Fz = 500-1250 N).  Sign convention of THIS model:
% positive slip angle -> positive lateral force; aligning torque = -t*Fy.
% Load a measured .tir file with READ_TIR for real design work.
T.name            = 'Representative FS slick (Mz fitted to paper Fig. 14)';
T.FNOMIN          = 1000;   % nominal load Fz0 [N]
T.UNLOADED_RADIUS = 0.235;  % R0 [m]
% --- scaling factors (lambda), all 1 by default
T.LFZO = 1; T.LCY = 1; T.LMUY = 1; T.LEY = 1; T.LKY = 1; T.LHY = 1;
T.LVY  = 1; T.LGAY = 1; T.LTR = 1; T.LRES = 1; T.LGAZ = 1;
% --- lateral force, pure side slip
T.PCY1 = 1.45;
T.PDY1 = 1.65;  T.PDY2 = -0.12; T.PDY3 = 0.50;
T.PEY1 = -0.20; T.PEY2 = -0.30; T.PEY3 = 0.00;  T.PEY4 = 0.00;
T.PKY1 = 40.0;  T.PKY2 = 1.80;  T.PKY3 = 0.30;
T.PHY1 = 0.0;   T.PHY2 = 0.0;   T.PHY3 = 0.0;
T.PVY1 = 0.0;   T.PVY2 = 0.0;   T.PVY3 = 0.10;  T.PVY4 = 0.0;
% --- aligning torque, pure side slip (fitted, see FIT_TYRE_MZ)
% (least-squares fit to digitised Fig. 14, RMS error 0.86 N m)
T.QBZ1 = 6.4015; T.QBZ2 = 1.1186; T.QBZ3 = 0.0; T.QBZ4 = 0.0; T.QBZ5 = 0.0;
T.QBZ9 = 0.0;    T.QBZ10 = 0.0;
T.QCZ1 = 1.3540;
T.QDZ1 = 0.1515; T.QDZ2 = -0.0404; T.QDZ3 = 0.0; T.QDZ4 = 0.0;
T.QDZ6 = 0.0;    T.QDZ7 = 0.0;    T.QDZ8 = 0.0; T.QDZ9 = 0.0;
T.QEZ1 = -4.6235; T.QEZ2 = -1.3546; T.QEZ3 = 0.0; T.QEZ4 = 0.0; T.QEZ5 = 0.0;
T.QHZ1 = 0.0;   T.QHZ2 = 0.0;   T.QHZ3 = 0.0; T.QHZ4 = 0.0;
T.ISO_W_SIGN = false;  % true if coefficients use the ISO-W slip sign (PKY1<0)
end
