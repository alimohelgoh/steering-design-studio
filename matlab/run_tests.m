function ok = run_tests()
%RUN_TESTS  Verification suite for the steering-system design model.
%
%   ok = RUN_TESTS() runs independent consistency checks and prints a
%   PASS/FAIL line for each.  Run it after any change to the code or to
%   the parameter set.

P0 = steering_params();
res = {};

%% 1  Loop-closure kinematics reproduce paper eqs 1-14 (both layouts)
for lay = {'rear', 'front'}
    P = P0;  P.steer.layout = lay{1};  P = derive_params(P);
    uu = linspace(-0.035, 0.035, 4001)';
    K  = steering_kinematics(P, uu);
    ok1 = ~isnan(K.dL);
    phi = deg2rad((2:2:20)');
    err = zeros(size(phi));
    for i = 1:numel(phi)
        ui = interp1(K.dL(ok1), uu(ok1), -phi(i));      % right turn, outer = left
        Ki = steering_kinematics(P, ui);
        err(i) = abs(-Ki.dR - trapezoid_paper(P, phi(i)));
    end
    res(end+1,:) = {sprintf('Kinematics = paper eqs (%s rack)', lay{1}), ...
                    rad2deg(max(err)), 1e-6, 'deg'};      %#ok<AGROW>
end

%% 2  Left/right mirror symmetry of the linkage
u = linspace(-0.03, 0.03, 101)';
K1 = steering_kinematics(P0, u);  K2 = steering_kinematics(P0, -u);
res(end+1,:) = {'Linkage mirror symmetry dL(u) = -dR(-u)', ...
                rad2deg(max(abs(K1.dL + K2.dR))), 1e-9, 'deg'};

%% 3  Rack-force route == virtual work (energy) route for T_sw
th = deg2rad(linspace(-120, 120, 61))';
h  = 1e-6;
uf = @(t) P0.steer.rackSign*P0.steer.rp*t;
K  = steering_kinematics(P0, uf(th));
Kp = steering_kinematics(P0, uf(th + h));  Km = steering_kinematics(P0, uf(th - h));
dLdt = (Kp.dL - Km.dL)/(2*h);  dRdt = (Kp.dR - Km.dR)/(2*h);
MzL = 40*sin(3*th) + 15;  MzR = -25*cos(2*th) + 5;           % arbitrary moments
S  = steering_loads(P0, K, MzL, MzR);
Tvw = -(MzL.*dLdt + MzR.*dRdt);
res(end+1,:) = {'Steering torque: rack route = virtual work', ...
                max(abs(S.Tsw - Tvw)), 1e-5, 'N m'};

%% 4  Exact kingpin moment of Fz at straight ahead (closed form)
G = P0.kpg;  Fz = 1000;
M = kingpin_moments(G, 'R', 0, 0, 0, Fz, 0);
ref = Fz*(G.rs*tan(G.upsilon) + G.n*tan(G.lambda))/norm([tan(G.upsilon) tan(G.lambda) 1]);
res(end+1,:) = {'Vertical-force KP moment (analytic)', abs(M.KP - ref), 1e-9, 'N m'};

%% 5  Exact formulation vs paper eqs 24-45 at straight ahead
o = [1 1];
Mx = kingpin_moments(G, 'R', 0, 150, -900, 800, 25);
Mp = kingpin_moments_paper(G, 0, 0, 800*o, 150*o, 900*o, 25*o);
dev = abs(Mx.Z - Mp.d.Z)/abs(Mx.Z)*100;
res(end+1,:) = {'Exact vs paper KP moment, straight ahead', dev, 3, '%'};

%% 6  Tyre: cornering stiffness and Mz fit to paper Fig. 14
T = P0.tyreFront;  da = 1e-6;
Ky_num = (mf_tyre_lateral(T, da, 1000, 0) - mf_tyre_lateral(T, -da, 1000, 0))/(2*da);
[~, ~, o6] = mf_tyre_lateral(T, 0, 1000, 0);
res(end+1,:) = {'MF slope dFy/dalpha = Ky', abs(Ky_num - o6.Ky)/o6.Ky*100, 1e-3, '%'};
[~, rmsFit] = fit_tyre_mz(T);
res(end+1,:) = {'MF Mz fit to paper Fig. 14 (RMS)', rmsFit, 1.5, 'N m'};

%% 7  Static wheel loads sum to the weight
Fz4 = wheel_loads(P0, 0, 12, 15);
res(end+1,:) = {'Wheel loads sum = m g (with ay)', abs(sum(Fz4) - P0.veh.m*P0.veh.g), 1e-9, 'N'};

%% 8  Sine steer: left and right peaks of T_sw are symmetric
P = P0;  P.man.type = 'sine';  P.man.amp_deg = 40;  P.man.freq = 0.5;  P.man.tEnd = 4;
R = simulate_maneuver(P);
sel = R.t >= 1;                 % skip the initial transient half cycle
asym = abs(max(R.S.Tsw(sel)) + min(R.S.Tsw(sel)))/max(abs(R.S.Tsw(sel)))*100;
res(end+1,:) = {'Sine steer: |T_sw| peak L/R symmetry', asym, 5, '%'};

%% 9  Straight running: no lateral motion, no net steering torque
P = P0;  P.man.amp_deg = 0;  P.man.tEnd = 0.5;
R = simulate_maneuver(P);
res(end+1,:) = {'Zero input: |T_sw|', max(abs(R.S.Tsw)), 1e-6, 'N m'};

%% ------------------------------------------------------------- report
ok = true;
fprintf('\n%-48s %12s %10s  %s\n', 'Test', 'Value', 'Tolerance', 'Result');
fprintf('%s\n', repmat('-', 1, 82));
for i = 1:size(res, 1)
    pass = res{i,2} <= res{i,3};
    ok = ok && pass;
    fprintf('%-48s %12.3g %10.3g  %-5s %s\n', res{i,1}, res{i,2}, res{i,3}, ...
        res{i,4}, ternary(pass, 'PASS', 'FAIL'));
end
fprintf('%s\nOVERALL: %s\n', repmat('-', 1, 82), ternary(ok, 'ALL TESTS PASSED', 'FAILURES'));
end

function s = ternary(c, a, b)
if c, s = a; else, s = b; end
end
