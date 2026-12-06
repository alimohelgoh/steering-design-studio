addpath(fullfile(fileparts(mfilename('fullpath')), '..', 'matlab'));
base = steering_params();
base.steer.p = 0.075; base.steer.Dp = 0.020; base = derive_params(base);
function o = runcase(P)
  A = ackermann_analysis(P); R = simulate_maneuver(P); C = structural_checks(P, R);
  o.tsw = C.Tsw_max; o.frack = C.rack.Fmax; o.ack = A.pctAck_lock; o.ay = max(abs(R.ay))/9.81;
  o.sfy = C.tieRod.SFyield; o.sfb = C.tieRod.SFbuckling; o.sfc = C.column.SF; o.rout = A.Rout_lock;
  o.lock = A.theta_lock_deg; o.ratio = A.ratio_centre;
end
% ---- default time histories
P = base; A = ackermann_analysis(P); R = simulate_maneuver(P);
mask = R.theta < -deg2rad(1);
Mp = kingpin_moments_paper(P.kpg, -R.delta(:,1), -R.delta(:,2), [R.Fz(:,2) R.Fz(:,1)], [R.Fx(:,2) R.Fx(:,1)], -[R.Fy(:,2) R.Fy(:,1)], [R.Mz(:,2) R.Mz(:,1)]);
D.t = R.t; D.theta = rad2deg(R.theta); D.Tsw = R.S.Tsw;
D.ML = [R.ML.Z R.ML.V/P.kpg.uL(3) R.ML.t/P.kpg.uL(3) R.ML.l/P.kpg.uL(3) R.ML.tyre/P.kpg.uL(3)];
D.MR = R.MR.Z; D.pL = Mp.l.Z; D.pR = Mp.d.Z; D.mask = double(mask);
D.outer = A.outer_deg; D.inner = A.inner_deg; D.innerAck = A.innerAck_deg;
dev = @(a, b) 100*mean(abs(a(mask) - b(mask)))/mean(abs(a(mask)));
D.devR = dev(R.MR.Z, Mp.d.Z); D.devL = dev(R.ML.Z, Mp.l.Z);
D.base = runcase(base);
% ---- sweeps
S = struct();
v = 2:1:10; for k=1:numel(v), P=base; P.kp.caster_deg=v(k); P=derive_params(P); S.caster(k)=runcase(P); end; S.caster_x=v;
for k=1:numel(v), P=base; P.kp.kpi_deg=v(k); P=derive_params(P); S.kpi(k)=runcase(P); end; S.kpi_x=v;
v = 8:3:26; for k=1:numel(v), P=base; P.steer.gamma_deg=v(k); P=derive_params(P); S.gamma(k)=runcase(P); end; S.gamma_x=v;
v = [0.015 0.020 0.025 0.030]; for k=1:numel(v), P=base; P.steer.Dp=v(k); P=derive_params(P); S.dp(k)=runcase(P); end; S.dp_x=v;
v = [30 40 50 60]; for k=1:numel(v), P=base; P.man.V=v(k)/3.6; P=derive_params(P); S.speed(k)=runcase(P); end; S.speed_x=v;
fid=fopen('reference_results.json','w'); fprintf(fid,'%s',jsonencode(struct('D',D,'S',S))); fclose(fid);
disp('ok');
