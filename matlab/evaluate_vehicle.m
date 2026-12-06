function R = evaluate_vehicle(t, x, P)
%EVALUATE_VEHICLE  Full vehicle + steering-system state at given time(s).
%
%   R = EVALUATE_VEHICLE(t, x, P)
%     t  time vector (n x 1);  x  states (n x 3) = [vy, r, ay_filtered]
%
%   Vehicle model: 3-DOF planar two-track (lateral, yaw, plus a first-order
%   load-transfer lag) at constant forward speed, with Magic Formula tyres
%   on all four wheels and the steering trapezoid of the paper setting the
%   individual front road-wheel angles.  The rear axle supplies the
%   tractive force that holds speed (RWD) or it is shared (AWD).
%
%   It returns every signal used for design: slip angles, wheel loads,
%   tyre forces, kingpin moment contributions, tie-rod and rack forces and
%   the steering-wheel torque.

t = t(:);  n = numel(t);
v  = P.veh;  vx = P.man.V;
vy = x(:,1);  r = x(:,2);  ayf = x(:,3);

% --- steering input and kinematics -------------------------------------
[th, thDot] = steer_profile(t, P.man);
u  = P.steer.rackSign * P.steer.rp * th;
K  = steering_kinematics(P, u);
if any(~K.valid)
    warning('evaluate_vehicle:toggle', ...
        'Steering linkage beyond toggle position - reduce input or travel.');
end
delta = [K.dL, K.dR, zeros(n,1), zeros(n,1)];          % FL FR RL RR

% --- wheel positions, velocities, slip angles --------------------------
xw = [ v.lf,  v.lf, -v.lr, -v.lr];
yw = [ v.tf/2, -v.tf/2, v.tr/2, -v.tr/2];
vxw = vx - r.*yw;
vyw = vy + r.*xw;
alpha = delta - atan2(vyw, vxw);

% --- loads and camber (inclination + = top leaning to +y) --------------
Fz = wheel_loads(P, zeros(n,1), ayf, vx);
cf = deg2rad(P.kp.camber_f_deg);  cr = deg2rad(P.kp.camber_r_deg);
gam = repmat([cf, -cf, cr, -cr], n, 1);

% --- tyre forces -------------------------------------------------------
Fy = zeros(n,4);  Mz = zeros(n,4);
for i = 1:2
    [Fy(:,i), Mz(:,i)] = mf_tyre_lateral(P.tyreFront, alpha(:,i), Fz(:,i), gam(:,i));
end
for i = 3:4
    [Fy(:,i), Mz(:,i)] = mf_tyre_lateral(P.tyreRear,  alpha(:,i), Fz(:,i), gam(:,i));
end

% --- longitudinal forces: rolling resistance + traction to hold speed --
Frr  = -v.f_rr*Fz;
Fdrag = 0.5*v.rho*v.CdA*vx^2;
c = cos(delta);  s = sin(delta);
% required total vehicle-x force so that dvx/dt = 0:  m(dvx - vy r) = sum Fx
FxReq = -v.m*vy.*r;
% tractive force needed (on top of rolling resistance)
FxRes = sum(Frr.*c - Fy.*s, 2) - Fdrag;           % without tractive force
Ftr = FxReq - FxRes;
switch upper(v.drive)
    case 'RWD', kF = 0;
    case 'AWD', kF = v.awdFront;
    otherwise,  error('evaluate_vehicle:drive', 'drive must be RWD or AWD');
end
% front tractive force acts along the steered wheel; small-angle split
Fx = Frr + [kF/2*Ftr, kF/2*Ftr, (1-kF)/2*Ftr, (1-kF)/2*Ftr];

% --- vehicle equations of motion ---------------------------------------
FxV = Fx.*c - Fy.*s;
FyV = Fx.*s + Fy.*c;
SFy = sum(FyV, 2);
SMz = sum(xw.*FyV - yw.*FxV, 2) + sum(Mz, 2);
ay  = SFy/v.m;
R.dx = [ay - vx*r, SMz/v.Iz, (ay - ayf)/v.tau_lt];

% --- steering-system loads (paper §3) ---------------------------------
G  = P.kpg;
ML = kingpin_moments(G, 'L', K.dL, Fx(:,1), Fy(:,1), Fz(:,1), Mz(:,1));
MR = kingpin_moments(G, 'R', K.dR, Fx(:,2), Fy(:,2), Fz(:,2), Mz(:,2));
S  = steering_loads(P, K, ML.Z, MR.Z, thDot);

% --- pack ---------------------------------------------------------------
R.t = t;  R.theta = th;  R.thetaDot = thDot;  R.u = u;
R.delta = delta;  R.alpha = alpha;  R.Fz = Fz;  R.Fy = Fy;  R.Fx = Fx;
R.Mz = Mz;  R.ay = ay;  R.ayf = ayf;  R.vy = vy;  R.r = r;
R.beta = atan2(vy, vx);  R.K = K;  R.ML = ML;  R.MR = MR;  R.S = S;
end
