function write_report(fid, P, A, A0, opt, applied, R, C, R2, C2)
%WRITE_REPORT  Formatted design summary (fid = 1 for the command window).

pf = @(ok) ternary(ok, 'PASS', 'FAIL');
w  = @(varargin) fprintf(fid, varargin{:});
line = repmat('-', 1, 74);

w('\n%s\n STEERING SYSTEM DESIGN REPORT\n', line);
w(' Model: Drakulic et al., IOP Conf. Ser. Mater. Sci. Eng. 1271 (2022) 012009\n');
w(' Date : %s\n%s\n', datestr(now, 'yyyy-mm-dd HH:MM'), line);

w('\n 1. GEOMETRY\n');
w('   Rack layout                       %s front axle\n', ternary(strcmpi(P.steer.layout,'rear'),'behind','ahead of'));
w('   Steering arm p / angle gamma      %6.1f mm / %5.2f deg\n', 1e3*P.steer.p, P.steer.gamma_deg);
w('   Axle-to-rack d / rack length h    %6.1f mm / %6.1f mm\n', 1e3*P.steer.d, 1e3*P.steer.h);
w('   Tie-rod length ls (derived)       %6.1f mm\n', 1e3*P.steer.ls);
w('   KP ground-point spacing b0        %6.1f mm\n', 1e3*P.steer.b0);
w('   Pinion pitch diameter             %6.1f mm  (%.1f mm rack / rev)\n', 1e3*P.steer.Dp, 1e3*pi*P.steer.Dp);
w('   KPI / caster                      %5.2f / %5.2f deg\n', P.kp.kpi_deg, P.kp.caster_deg);
w('   Scrub radius rs / mech. trail n   %6.1f mm / %6.1f mm\n', 1e3*P.kpg.rs, 1e3*P.kpg.n);
w('   lM / alphaM / beta_ZiKP           %6.1f mm / %5.2f deg / %5.2f deg\n', ...
  1e3*P.kpg.lM, rad2deg(P.kpg.alphaM), rad2deg(P.kpg.betaZ));

w('\n 2. KINEMATICS (full lock, rack travel %.1f mm)\n', 1e3*P.steer.rackTravelMax);
w('   Steering-wheel angle to lock      %6.1f deg\n', A.theta_lock_deg);
w('   Inner / outer wheel angle         %6.2f / %6.2f deg\n', A.inner_lock_deg, A.outer_lock_deg);
w('   Ackermann at full lock            %6.1f %%\n', A.pctAck_lock);
w('   Steering ratio on centre          %6.2f : 1\n', A.ratio_centre);
w('   Outer-wheel turning radius        %6.2f m   (limit %.2f m)  %s\n', ...
  A.Rout_lock, P.design.turnRadiusMax, pf(A.Rout_lock <= P.design.turnRadiusMax));
w('   Optimised gamma for %3.0f %% Ack.   %6.2f deg (RMS err %.3f deg; current %.3f deg)%s\n', ...
  opt.target, opt.gamma_deg, opt.rmsErr_deg, opt.rmsErr_initial_deg, ...
  ternary(applied, '  [APPLIED]', '  [not applied]'));

w('\n 3. MANOEUVRE  "%s", %.0f km/h, steering-wheel amplitude %.0f deg\n', ...
  P.man.type, 3.6*P.man.V, P.man.amp_deg);
w('   Peak lateral acceleration         %6.2f g\n', max(abs(R.ay))/P.veh.g);
w('   Peak slip angle  left / right     %6.2f / %6.2f deg\n', ...
  max(abs(rad2deg(R.alpha(:,1)))), max(abs(rad2deg(R.alpha(:,2)))));
w('   Peak wheel load  FL / FR          %6.0f / %6.0f N\n', max(R.Fz(:,1)), max(R.Fz(:,2)));
w('   Peak rack force from L / R wheel  %6.0f / %6.0f N\n', C.rack.FmaxL, C.rack.FmaxR);
w('   Peak total rack force             %6.0f N\n', C.rack.Fmax);
w('   Peak tie-rod tension / compr.     %6.0f / %6.0f N\n', C.tieRod.Tmax_tension, C.tieRod.Tmax_compression);
w('   Peak steering-wheel torque        %6.2f N m (limit %.0f N m)  %s\n', ...
  C.Tsw_max, P.design.TswMax, pf(C.Tsw_ok));
w('   Exact vs paper formulation (mean |dev|, right turn): R %.1f %%, L %.1f %%\n', ...
  R.paper.devR_pct, R.paper.devL_pct);

w('\n 4. STRUCTURAL CHECKS  (load factor %.1f, required SF >= %.2f)\n', P.str.loadFactor, P.str.SFmin);
w('   Tie rod %4.1f x %4.2f mm: sigma = %6.1f MPa  SF_yield    = %6.2f  %s\n', ...
  1e3*P.str.tieRod.D, 1e3*P.str.tieRod.t, C.tieRod.sigma/1e6, C.tieRod.SFyield, pf(C.tieRod.SFyield >= P.str.SFmin));
w('                             Pcr   = %6.0f N    SF_buckling = %6.2f  %s\n', ...
  C.tieRod.Pcr, C.tieRod.SFbuckling, pf(C.tieRod.SFbuckling >= P.str.SFmin));
w('   Column  %4.1f x %4.2f mm: tau   = %6.1f MPa  SF_shear    = %6.2f  %s\n', ...
  1e3*P.str.column.D, 1e3*P.str.column.t, C.column.tau/1e6, C.column.SF, pf(C.column.SF >= P.str.SFmin));

w('\n 5. BOTH-DIRECTION CHECK (sine steer +/-%.0f deg, %.2f Hz)\n', R2.P.man.amp_deg, R2.P.man.freq);
w('   Peak steering-wheel torque        %6.2f N m\n', C2.Tsw_max);
w('   Peak rack force                   %6.0f N\n', C2.rack.Fmax);

w('\n OVERALL: %s\n%s\n', pf(C.pass && C2.pass && A.Rout_lock <= P.design.turnRadiusMax), line);
end

function s = ternary(c, a, b)
if c, s = a; else, s = b; end
end
