function [Popt, info] = optimize_trapezoid(P, target, outerMax_deg)
%OPTIMIZE_TRAPEZOID  Choose the steering-arm angle gamma for a target % Ackermann.
%
%   [Popt, info] = OPTIMIZE_TRAPEZOID(P, target, outerMax_deg)
%     target        desired percent Ackermann (default P.design.ackermannTarget)
%     outerMax_deg  outer-wheel range used in the fit (default P.design.outerMax_deg)
%
%   Minimises the RMS error between the linkage inner-wheel angle and the
%   target inner angle  d_i* = d_o + target/100 * (d_iAck - d_o)  over the
%   outer-wheel range, with the bounded 1-D search FMINBND on gamma.
%   All other geometry (p, d, h, b0) is held; the tie-rod length follows.

if nargin < 2 || isempty(target),       target = P.design.ackermannTarget; end
if nargin < 3 || isempty(outerMax_deg), outerMax_deg = P.design.outerMax_deg; end

cost = @(g) ack_cost(P, g, target, outerMax_deg);
[gOpt, fval] = fminbnd(cost, 0, 35, optimset('TolX', 1e-4));

Popt = P;
Popt.steer.gamma_deg = gOpt;
Popt = derive_params(Popt);
info.gamma_deg = gOpt;
info.rmsErr_deg = fval;
info.target = target;
info.gamma_initial_deg = P.steer.gamma_deg;
info.rmsErr_initial_deg = cost(P.steer.gamma_deg);
end

function e = ack_cost(P, g, target, outerMax_deg)
P.steer.gamma_deg = g;
P = derive_params(P);
u = linspace(0, 1.5*P.steer.rackTravelMax, 400)'*P.steer.rackSign;
K = steering_kinematics(P, u);
ok = K.valid & K.dR > 0;
dout = K.dR(ok);  di = K.dL(ok);
sel = dout >= deg2rad(1) & dout <= deg2rad(outerMax_deg);
if nnz(sel) < 5, e = 1e3; return; end
dout = dout(sel);  di = di(sel);
diAck = atan2(1, cot(dout) - P.steer.b0/P.veh.L);
diT   = dout + target/100*(diAck - dout);
e = rad2deg(sqrt(mean((di - diT).^2)));
end
