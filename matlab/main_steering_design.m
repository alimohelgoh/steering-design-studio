%MAIN_STEERING_DESIGN  Design study of a Formula Student rack-and-pinion steering system.
%
%   Implementation of:
%     M. Drakulic, L. Stojnic, I. Blagojevic, A. Djuric, S. Peric,
%     "Development of mathematical model for design of vehicle steering
%     system", IOP Conf. Ser.: Mater. Sci. Eng. 1271 (2022) 012009.
%
%   Work flow
%     1  Load parameters (edit STEERING_PARAMS or override below)
%     2  Steering-trapezoid kinematics / Ackermann study       (paper §2)
%     3  Optional optimisation of the steering-arm angle gamma
%     4  Vehicle manoeuvre of paper §4 (50 km/h, 0 -> 70 deg -> 0)
%        -> slip angles, wheel loads, kingpin moments, tie-rod and rack
%           forces, steering-wheel torque                     (paper §3)
%     5  Cross-check against the paper's own formulation (eqs 15-45)
%     6  Structural checks of tie rods and steering column
%     7  Both-direction manoeuvre (sine steer) - removes the paper's
%        right-turn-only restriction
%     8  Report (console + results/design_report.txt), figures, .mat file
%
%   Requires base MATLAB only (R2016b or later; no toolboxes).  Also runs in
%   GNU Octave >= 6.

clear; close all; clc;
here = fileparts(mfilename('fullpath'));
if isempty(here), here = pwd; end
addpath(here);
outDir = fullfile(here, 'results');
if ~exist(outDir, 'dir'), mkdir(outDir); end

%% 1 ---------------------------------------------------------- Parameters
P = steering_params();
% --- examples of overriding inputs -------------------------------------
% P.steer.gamma_deg = 16;  P.steer.Dp = 0.022;  P = derive_params(P);
% P.tyreFront = read_tir('my_tyre.tir');  P.tyreRear = P.tyreFront;
DO_OPTIMISE  = false;   % true: apply the optimised gamma before simulating

%% 2 ------------------------------------------------- Kinematics study
A0 = ackermann_analysis(P);

%% 3 -------------------------------------------------- Optimise gamma
[Popt, opt] = optimize_trapezoid(P);
if DO_OPTIMISE
    P = Popt;
end
A = ackermann_analysis(P);

%% 4 ------------------------------------------------ Paper manoeuvre
R = simulate_maneuver(P);

%% 5 -------------------------- Cross-check with the paper formulation
% Paper model is valid for right turns only (outer = left wheel).
mask = R.theta < -deg2rad(1);
o = ones(size(R.t));
R.paper.mask = mask;
R.paper.M = kingpin_moments_paper(P.kpg, -R.delta(:,1), -R.delta(:,2), ...
    [R.Fz(:,2) R.Fz(:,1)], [R.Fx(:,2) R.Fx(:,1)], ...
    -[R.Fy(:,2) R.Fy(:,1)], [R.Mz(:,2) R.Mz(:,1)]);
dev = @(a, b) 100*mean(abs(a(mask) - b(mask)))/mean(abs(a(mask)));
R.paper.devR_pct = dev(R.MR.Z, R.paper.M.d.Z);
R.paper.devL_pct = dev(R.ML.Z, R.paper.M.l.Z);

%% 6 ------------------------------------------- Structural checks
C = structural_checks(P, R);

%% 7 ------------------------------------- Both directions (sine steer)
P2 = P;
P2.man.type = 'sine';  P2.man.amp_deg = 60;  P2.man.freq = 0.5;  P2.man.tEnd = 4;
R2 = simulate_maneuver(P2);
C2 = structural_checks(P2, R2);

%% 8 ------------------------------------------------------ Reporting
figs = plot_results(P, A, R, outDir);

f7 = figure('Name', 'Sine steer', 'Color', 'w', 'Position', [180 180 1150 420]);
subplot(1,2,1); hold on; grid on; box on;
plot(R2.t, rad2deg(R2.theta)/10, 'Color', [0.54 0.54 0.52], 'LineWidth', 1.5);
plot(R2.t, R2.S.Tsw, 'Color', [0.165 0.471 0.839], 'LineWidth', 2);
xlabel('Time [s]'); ylabel('Value');
legend({'Steering-wheel angle / 10 [deg]', 'Steering-wheel torque [N m]'}, 'Location', 'best');
title('Sine steer, both directions');
subplot(1,2,2); hold on; grid on; box on;
plot(R2.t, R2.S.FrL, 'Color', [0.165 0.471 0.839], 'LineWidth', 2);
plot(R2.t, R2.S.FrR, 'Color', [0.922 0.408 0.204], 'LineWidth', 2);
xlabel('Time [s]'); ylabel('Rack force [N]');
legend({'From left wheel', 'From right wheel'}, 'Location', 'best');
title('Rack force by wheel');
print(f7, fullfile(outDir, '07_sine_steer.png'), '-dpng', '-r150');

fid = fopen(fullfile(outDir, 'design_report.txt'), 'w');
for out = [1, fid]
    write_report(out, P, A, A0, opt, DO_OPTIMISE, R, C, R2, C2);
end
fclose(fid);

save(fullfile(outDir, 'steering_results.mat'), 'P', 'A', 'R', 'C', 'R2', 'C2', 'opt');
fprintf('\nResults written to %s\n', outDir);
