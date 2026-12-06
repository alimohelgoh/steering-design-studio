function figs = plot_results(P, A, R, outDir)
%PLOT_RESULTS  Design plots for the steering-system model.
%
%   figs = PLOT_RESULTS(P, A, R, outDir)
%     A  Ackermann study (ACKERMANN_ANALYSIS)
%     R  manoeuvre results (SIMULATE_MANEUVER)
%     outDir  if given, each figure is saved there as PNG (150 dpi)
%
%   Figures (paper figure numbers in brackets):
%     1  Steering-trapezoid kinematics and plan view          [Figs 1-2]
%     2  Tyre characteristics, Magic Formula                  [Fig 14]
%     3  Manoeuvre: steering input, wheel angles, slip, loads [Figs 13,15,16]
%     4  Steering loads: rack forces, tie rods, wheel torque  [Figs 17-19]
%     5  Kingpin moment contributions per wheel               [§3.2-3.5]
%     6  Exact vs paper kingpin-moment formulation            [eqs 15-45]

if nargin < 4, outDir = ''; end
c = palette();
figs = gobjects_compat(6);

% ===================================================== 1 Kinematics
figs(1) = newfig('Steering trapezoid kinematics', [60 60 1150 820]);
subplot(2,2,1); hold on;
plot(A.outer_deg, A.inner_deg, '-', 'Color', c(1,:), 'LineWidth', 2);
plot(A.outer_deg, A.innerAck_deg, '--', 'Color', c(2,:), 'LineWidth', 2);
plot(A.outer_deg, A.outer_deg, ':', 'Color', c(8,:), 'LineWidth', 1.5);
xlabel('Outer wheel angle [deg]'); ylabel('Inner wheel angle [deg]');
title('Inner vs outer wheel angle');
legend({'Linkage', 'Ideal Ackermann', 'Parallel'}, 'Location', 'northwest');
styl();
subplot(2,2,2); hold on;
plot(A.outer_deg, A.pctAck, '-', 'Color', c(1,:), 'LineWidth', 2);
xlabel('Outer wheel angle [deg]'); ylabel('Ackermann [%]');
title(sprintf('Percent Ackermann (%.0f %% at full lock)', A.pctAck_lock));
styl();
subplot(2,2,3); hold on;
plot(A.theta_deg, A.ratio, '-', 'Color', c(1,:), 'LineWidth', 2);
xlabel('Steering-wheel angle [deg]'); ylabel('Steering ratio [-]');
title('Overall steering ratio  d\theta / d\delta_{mean}');
styl();
subplot(2,2,4); hold on;
draw_linkage(A.Kcentre, c(8,:), '-');
draw_linkage(A.Klock,   c(1,:), '-');
axis equal; axis tight;
yl = ylim; ylim(yl + [-0.04 0.04]); xl = xlim; xlim(xl + [-0.03 0.03]);
xlabel('y (lateral, + = left) [m]'); ylabel('x (+ = forward) [m]');
set(gca, 'XDir', 'reverse');
title(sprintf('Plan view from above, to scale (%s rack): grey straight, blue full left lock', P.steer.layout));
styl();
figtitle(sprintf(['Steering trapezoid  |  p = %.0f mm, \\gamma = %.1f deg, d = %.0f mm, ', ...
    'h = %.0f mm, l_s = %.0f mm'], 1e3*P.steer.p, P.steer.gamma_deg, 1e3*P.steer.d, ...
    1e3*P.steer.h, 1e3*P.steer.ls));
save_fig(figs(1), outDir, '01_kinematics');

% ===================================================== 2 Tyre
figs(2) = newfig('Tyre characteristics', [80 80 1150 450]);
a = deg2rad(linspace(-12, 12, 241));
FzSet = [500 750 1000 1250];
subplot(1,2,1); hold on;
for k = 1:4
    Fy = mf_tyre_lateral(P.tyreFront, a, FzSet(k), 0);
    plot(rad2deg(a), Fy, 'Color', c(k,:), 'LineWidth', 2);
end
xlabel('Slip angle [deg]'); ylabel('F_y [N]'); title('Lateral force F_{y0}');
legend(arrayfun(@(f) sprintf('F_z = %d N', f), FzSet, 'UniformOutput', false), ...
    'Location', 'southeast');
styl();
subplot(1,2,2); hold on;
D = {500, [1 6;2 11;3 14;4 13;6 9;8 4.5;9 3]; 750, [1 12;2 23;3 28;4 27;6 18;8 8;9 5];
    1000, [1 18;2 35;3 43;4 41;6 27;8 11;9 5]; 1250, [1 25;2 47;3 56;4 53;6 34;8 10;9 0]};
h = zeros(1,5);
for k = 1:4
    [~, Mz] = mf_tyre_lateral(P.tyreFront, a, FzSet(k), 0);
    h(k) = plot(rad2deg(a), -Mz, 'Color', c(k,:), 'LineWidth', 2);
    h(5) = plot(D{k,2}(:,1), D{k,2}(:,2), 'o', 'Color', c(k,:), ...
        'MarkerFaceColor', 'w', 'MarkerSize', 6, 'LineWidth', 1.5);
end
xlabel('Slip angle [deg]'); ylabel('Aligning torque [N m]');
title('Aligning torque M_{z0}  (sign as paper Fig. 14)');
legend(h, [arrayfun(@(f) sprintf('F_z = %d N', f), FzSet, 'UniformOutput', false), ...
    {'Digitised, paper Fig. 14'}], 'Location', 'southeast');
styl();
figtitle(['Magic Formula 5.2, pure side slip  |  ', strrep(P.tyreFront.name, '_', '\_')]);
save_fig(figs(2), outDir, '02_tyre');

% ===================================================== 3 Manoeuvre
t = R.t;
figs(3) = newfig('Manoeuvre', [100 100 1150 820]);
subplot(2,2,1); hold on;
plot(t, rad2deg(R.theta), 'Color', c(1,:), 'LineWidth', 2);
xlabel('Time [s]'); ylabel('Steering-wheel angle [deg]');
title('Steering-wheel input  (- = right)'); styl();
subplot(2,2,2); hold on;
plot(t, rad2deg(R.delta(:,1)), 'Color', c(1,:), 'LineWidth', 2);
plot(t, rad2deg(R.delta(:,2)), 'Color', c(2,:), 'LineWidth', 2);
plot(t, rad2deg(R.alpha(:,1)), '--', 'Color', c(1,:), 'LineWidth', 2);
plot(t, rad2deg(R.alpha(:,2)), '--', 'Color', c(2,:), 'LineWidth', 2);
xlabel('Time [s]'); ylabel('Angle [deg]');
title('Road-wheel angles (solid) and slip angles (dashed)');
legend({'\delta left', '\delta right', '\alpha left', '\alpha right'}, 'Location', 'best');
styl();
subplot(2,2,3); hold on;
lbl = {'FL', 'FR', 'RL', 'RR'};
for k = 1:4, plot(t, R.Fz(:,k), 'Color', c(k,:), 'LineWidth', 2); end
xlabel('Time [s]'); ylabel('F_z [N]'); title('Vertical wheel loads');
legend(lbl, 'Location', 'best'); styl();
subplot(2,2,4); hold on;
plot(t, R.ay/P.veh.g, 'Color', c(1,:), 'LineWidth', 2);
xlabel('Time [s]'); ylabel('a_y [g]');
title('Lateral acceleration'); styl();
figtitle(sprintf('Manoeuvre "%s" at %.0f km/h', P.man.type, 3.6*P.man.V));
save_fig(figs(3), outDir, '03_manoeuvre');

% ===================================================== 4 Steering loads
figs(4) = newfig('Steering loads', [120 120 1150 820]);
subplot(2,2,1); hold on;
plot(t, R.S.FrL, 'Color', c(1,:), 'LineWidth', 2);
plot(t, R.S.FrR, 'Color', c(2,:), 'LineWidth', 2);
plot(t, R.S.Frack, 'Color', c(8,:), 'LineWidth', 1.5);
xlabel('Time [s]'); ylabel('Rack force [N]');
title('Rack axial force by wheel  (+ = towards left)');
legend({'From left wheel', 'From right wheel', 'Total'}, 'Location', 'best'); styl();
subplot(2,2,2); hold on;
plot(t, R.S.TL, 'Color', c(1,:), 'LineWidth', 2);
plot(t, R.S.TR, 'Color', c(2,:), 'LineWidth', 2);
xlabel('Time [s]'); ylabel('Tie-rod force [N]');
title('Tie-rod axial force  (+ = tension)');
legend({'Left', 'Right'}, 'Location', 'best'); styl();
subplot(2,2,3); hold on;
plot(t, R.S.Tsw, 'Color', c(1,:), 'LineWidth', 2);
yl = P.design.TswMax;
plot(t([1 end]), [yl yl], ':', 'Color', c(8,:), 'LineWidth', 1.5);
plot(t([1 end]), -[yl yl], ':', 'Color', c(8,:), 'LineWidth', 1.5);
ylim(1.15*[-yl yl]);
xlabel('Time [s]'); ylabel('T_{sw} [N m]');
title('Steering-wheel torque (driver)  (dotted = design limit)'); styl();
subplot(2,2,4); hold on;
plot(abs(rad2deg(R.theta)), abs(R.S.Tsw), 'Color', c(1,:), 'LineWidth', 2);
xlabel('|Steering-wheel angle| [deg]'); ylabel('|T_{sw}| [N m]');
title('Steering-wheel torque vs angle (hysteresis = dynamics)'); styl();
figtitle(sprintf('Steering-system loads  |  pinion D = %.0f mm, \\eta = %.2f', ...
    1e3*P.steer.Dp, P.steer.eta));
save_fig(figs(4), outDir, '04_steering_loads');

% ===================================================== 5 Contributions
figs(5) = newfig('Kingpin moment contributions', [140 140 1150 450]);
M = {R.ML, R.MR};  nm = {'Left wheel', 'Right wheel'};
for w = 1:2
    subplot(1,2,w); hold on;
    uz = 1;  if w == 1, uz = P.kpg.uL(3); else, uz = P.kpg.uR(3); end
    plot(t, M{w}.V/uz,    'Color', c(1,:), 'LineWidth', 2);
    plot(t, M{w}.t/uz,    'Color', c(2,:), 'LineWidth', 2);
    plot(t, M{w}.l/uz,    'Color', c(3,:), 'LineWidth', 2);
    plot(t, M{w}.tyre/uz, 'Color', c(4,:), 'LineWidth', 2);
    plot(t, M{w}.Z,       'Color', [0.1 0.1 0.1], 'LineWidth', 1.5);
    xlabel('Time [s]'); ylabel('M_Z [N m]'); title(nm{w});
    legend({'Vertical F_z', 'Longitudinal F_x', 'Lateral F_y', 'Tyre M_z', 'Total'}, ...
        'Location', 'best');
    styl();
end
figtitle('Moments about the steering axis (planar equivalent, + = CCW)');
save_fig(figs(5), outDir, '05_moment_contributions');

% ===================================================== 6 Paper vs exact
figs(6) = newfig('Exact vs paper formulation', [160 160 1150 450]);
if isfield(R, 'paper')
    mask = R.paper.mask;
    for w = 1:2
        subplot(1,2,w); hold on;
        if w == 1, ex = R.MR.Z; pp = R.paper.M.d.Z; ttl = 'Right wheel (inner)';
        else,      ex = R.ML.Z; pp = R.paper.M.l.Z; ttl = 'Left wheel (outer)'; end
        ex(~mask) = NaN;  pp(~mask) = NaN;
        plot(t, ex, 'Color', c(1,:), 'LineWidth', 2);
        plot(t, pp, '--', 'Color', c(2,:), 'LineWidth', 2);
        xlabel('Time [s]'); ylabel('M_Z [N m]  (+ = resisting right turn)');
        title(ttl);
        legend({'Exact 3-D (this model)', 'Paper eqs 15-45, 72-73'}, 'Location', 'best');
        styl();
    end
    figtitle('Total moment about Z - exact formulation vs paper formulation (right turn)');
end
save_fig(figs(6), outDir, '06_exact_vs_paper');
end

% =========================================================================
function c = palette()
% Validated categorical order (blue, orange, aqua, yellow, magenta, green,
% violet) + neutral grey for reference lines.
hex = {'2a78d6','eb6834','1baf7a','eda100','e87ba4','008300','6250d6','8a8984'};
c = zeros(numel(hex), 3);
for k = 1:numel(hex), c(k,:) = sscanf(hex{k}, '%2x%2x%2x')'/255; end
end

function f = newfig(name, pos)
f = figure('Name', name, 'Color', 'w', 'Position', pos);
end

function styl()
grid on; box on;
set(gca, 'GridAlpha', 0.15, 'FontSize', 10, 'LineWidth', 0.75, ...
    'XColor', [0.32 0.32 0.31], 'YColor', [0.32 0.32 0.31]);
end

function figtitle(str)
if exist('sgtitle', 'file') || exist('sgtitle', 'builtin')
    sgtitle(str, 'FontWeight', 'bold', 'FontSize', 12);
else
    annotation('textbox', [0 0.955 1 0.045], 'String', str, 'EdgeColor', 'none', ...
        'HorizontalAlignment', 'center', 'FontWeight', 'bold', 'FontSize', 12);
end
end

function draw_linkage(K, col, ls)
pts = @(a, b) plot([a(2) b(2)], [a(1) b(1)], ls, 'Color', col, 'LineWidth', 2);
pts(K.KL, K.AL(1,:));  pts(K.AL(1,:), K.JL(1,:));
pts(K.JL(1,:), K.JR(1,:));
pts(K.JR(1,:), K.AR(1,:));  pts(K.AR(1,:), K.KR);
plot([K.KL(2) K.KR(2)], [K.KL(1) K.KR(1)], ':', 'Color', [0.6 0.6 0.6], 'LineWidth', 1);
plot([K.KL(2) K.KR(2)], [K.KL(1) K.KR(1)], 'o', 'Color', col, ...
    'MarkerFaceColor', col, 'MarkerSize', 6);
end

function save_fig(f, outDir, name)
if isempty(outDir), return; end
if ~exist(outDir, 'dir'), mkdir(outDir); end
print(f, fullfile(outDir, [name '.png']), '-dpng', '-r150');
end

function g = gobjects_compat(n)
if exist('gobjects', 'file') || exist('gobjects', 'builtin')
    g = gobjects(1, n);
else
    g = zeros(1, n);
end
end
