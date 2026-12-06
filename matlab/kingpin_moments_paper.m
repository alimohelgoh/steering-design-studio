function M = kingpin_moments_paper(G, phi, psi, Fz, Ft, Fl, Mz0)
%KINGPIN_MOMENTS_PAPER  Reference implementation of paper eqs (15)-(45), (72)-(73).
%
%   M = KINGPIN_MOMENTS_PAPER(G, phi, psi, Fz, Ft, Fl, Mz0)  for a RIGHT turn
%     phi   outer (left)  wheel angle, magnitude [rad]
%     psi   inner (right) wheel angle, magnitude [rad]
%     Fz    [FzR FzL]  vertical loads [N]
%     Ft    [FtR FtL]  longitudinal forces, + = traction [N]
%     Fl    [FlR FlL]  lateral forces, + = towards the turn centre (right) [N]
%     Mz0   [MzR MzL]  tyre aligning torque, + = resisting the right turn [N m]
%
%   Returns M.d and M.l (right / left wheel) with fields V, t, l, tyre and
%   Z (eqs 72-73), using the paper's sign rule: + = resisting the turn.
%   Used by RUN_TESTS / MAIN to cross-check the exact formulation.

phi = phi(:);  psi = psi(:);
lam = G.lambda;  ups = G.upsilon;  aM = G.alphaM;  lM = G.lM;  bZ = G.betaZ;

% eqs (17)-(22): orientation of the plane (kingpin axis, lM arm)
dpd = lM*sin(aM + psi)/tan(ups);                  % (17)
bpd = lM*cos(aM + psi) + dpd*tan(lam);            % (18)
thd = atan(dpd./(bpd.*sin(aM + psi)));            % (19)
dpl = lM*sin(aM - phi)/tan(ups);                  % (20)
bpl = lM*cos(aM - phi) + dpl*tan(lam);            % (21)
thl = atan(dpl./(bpl.*sin(aM - phi)));            % (22)

% eqs (24)-(29): vertical forces
FZnd = Fz(:,1).*cos(thd);                         % (24)
M.d.V = FZnd*lM*cos(bZ);                          % (25)-(26)
FZnl = -sign(bpl).*Fz(:,2).*cos(thl);             % (27)
M.l.V = FZnl*lM*cos(bZ);                          % (28)-(29)

% eqs (30)-(37): traction / braking forces
M.d.t =  Ft(:,1).*cos(aM + psi).*cos(pi/2 - thd)*lM*cos(bZ);   % (30)-(33)
M.l.t = -Ft(:,2).*cos(aM - phi).*cos(pi/2 - thl)*lM*cos(bZ);   % (34)-(37)

% eqs (38)-(45): lateral forces
M.d.l = Fl(:,1).*sin(aM + psi).*cos(pi/2 - thd)*lM*cos(bZ);    % (38)-(41)
M.l.l = Fl(:,2).*sin(aM - phi).*cos(pi/2 - thl)*lM*cos(bZ);    % (42)-(45)

M.d.tyre = Mz0(:,1);  M.l.tyre = Mz0(:,2);

M.d.Z = M.d.V + M.d.t + M.d.l + M.d.tyre;         % (72)
M.l.Z = M.l.V + M.l.t + M.l.l + M.l.tyre;         % (73)
end
