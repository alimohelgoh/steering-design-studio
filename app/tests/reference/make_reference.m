function make_reference()
%MAKE_REFERENCE  Run the ORIGINAL MATLAB model for the test cases and write
%   JSON files used by the Python numerical-equivalence tests.
%   The model functions in ../../../matlab are called unchanged; the
%   sequence below reproduces main_steering_design.m steps 1-7 without plots.
here = fileparts(mfilename('fullpath'));
addpath(fullfile(here, '..', '..', '..', 'matlab'));   % repository's matlab/ folder
cases = {};

P = steering_params();
cases{end+1} = {'default', P, false};

P = steering_params(); P.steer.layout = 'front'; P.steer.gamma_deg = 12;
P.steer.d = 0.09; P = derive_params(P);
cases{end+1} = {'front_layout', P, false};

P = steering_params(); P.veh.drive = 'AWD'; P.veh.awdFront = 0.3; P.veh.ClA = 3.0;
P.kp.camber_f_deg = -2; P.kp.camber_r_deg = -1.5; P.steer.eta = 0.9;
P.kp.caster_deg = 4; P.kp.kpi_deg = 8; P.kp.dx = 0.01; P.man.amp_deg = 50;
P = derive_params(P);
cases{end+1} = {'awd_aero_eta', P, false};

P = steering_params(); P.design.ackermannTarget = 60;
cases{end+1} = {'optimised_60pct', P, true};

P = steering_params(); P.man.type = 'ramp'; P.man.amp_deg = 90; P.man.tEnd = 3;
cases{end+1} = {'ramp', P, false};

for k = 1:numel(cases)
    name = cases{k}{1};  P = cases{k}{2};  doOpt = cases{k}{3};
    out = run_case(P, doOpt);
    fid = fopen(fullfile(here, [name '.json']), 'w');
    fprintf(fid, '%s', jsonencode(out));
    fclose(fid);
    fprintf('wrote %s  (peak Tsw %.4f N m)\n', name, out.C.Tsw_max);
end
end

function out = run_case(P, doOpt)
[Popt, opt] = optimize_trapezoid(P);
if doOpt, P = Popt; end
A = ackermann_analysis(P);
R = simulate_maneuver(P);
mask = R.theta < -deg2rad(1);
Mp = kingpin_moments_paper(P.kpg, -R.delta(:,1), -R.delta(:,2), ...
    [R.Fz(:,2) R.Fz(:,1)], [R.Fx(:,2) R.Fx(:,1)], ...
    -[R.Fy(:,2) R.Fy(:,1)], [R.Mz(:,2) R.Mz(:,1)]);
dev = @(a, b) 100*mean(abs(a(mask) - b(mask)))/mean(abs(a(mask)));
C = structural_checks(P, R);
P2 = P; P2.man.type = 'sine'; P2.man.amp_deg = 60; P2.man.freq = 0.5; P2.man.tEnd = 4;
R2 = simulate_maneuver(P2);
C2 = structural_checks(P2, R2);

out.derived = struct('b0', P.steer.b0, 'ls', P.steer.ls, 'rackSign', P.steer.rackSign, ...
    'n', P.kpg.n, 'rs', P.kpg.rs, 'lM', P.kpg.lM, 'alphaM', P.kpg.alphaM, ...
    'betaZ', P.kpg.betaZ, 'lf', P.veh.lf, 'lr', P.veh.lr, 'gamma_deg', P.steer.gamma_deg);
out.opt = opt;
out.A = struct('theta_deg', A.theta_deg, 'inner_deg', A.inner_deg, 'outer_deg', A.outer_deg, ...
    'innerAck_deg', A.innerAck_deg, 'pctAck', A.pctAck, 'ratio', A.ratio, ...
    'theta_lock_deg', A.theta_lock_deg, 'inner_lock_deg', A.inner_lock_deg, ...
    'outer_lock_deg', A.outer_lock_deg, 'pctAck_lock', A.pctAck_lock, ...
    'Rout_lock', A.Rout_lock, 'ratio_centre', A.ratio_centre);
out.R = series(R);
out.R.paperZd = Mp.d.Z;  out.R.paperZl = Mp.l.Z;
out.R.devR = dev(R.MR.Z, Mp.d.Z);  out.R.devL = dev(R.ML.Z, Mp.l.Z);
out.C = C;
out.R2 = series(R2);
out.C2 = C2;
end

function s = series(R)
s = struct('t', R.t, 'theta', R.theta, 'u', R.u, 'delta', R.delta, 'alpha', R.alpha, ...
    'Fz', R.Fz, 'Fy', R.Fy, 'Fx', R.Fx, 'Mz', R.Mz, 'ay', R.ay, 'vy', R.vy, 'r', R.r, ...
    'MLZ', R.ML.Z, 'MRZ', R.MR.Z, 'MLV', R.ML.V, 'MLt', R.ML.t, 'MLl', R.ML.l, ...
    'MLtyre', R.ML.tyre, 'MRV', R.MR.V, 'MRt', R.MR.t, 'MRl', R.MR.l, 'MRtyre', R.MR.tyre, ...
    'TL', R.S.TL, 'TR', R.S.TR, 'FrL', R.S.FrL, 'FrR', R.S.FrR, 'Frack', R.S.Frack, ...
    'Tsw', R.S.Tsw);
end
