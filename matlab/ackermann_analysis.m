function A = ackermann_analysis(P, nPts)
%ACKERMANN_ANALYSIS  Steering-trapezoid geometry study (paper §2).
%
%   A = ACKERMANN_ANALYSIS(P) sweeps the rack over its full travel and
%   returns, for a LEFT turn (inner = left wheel; the linkage is symmetric):
%     theta_deg    steering-wheel angle                      [deg]
%     outer_deg    outer road-wheel angle                    [deg]
%     inner_deg    inner road-wheel angle (linkage)          [deg]
%     innerAck_deg ideal Ackermann inner angle               [deg]
%                  cot(d_o) - cot(d_i) = b0/L
%     pctAck       percent Ackermann (d_i-d_o)/(d_iAck-d_o)*100   [%]
%     ratio        overall steering ratio d(theta)/d(mean delta)  [-]
%     Rout         outer-wheel turning radius, kinematic (no slip) [m]
%   plus scalar summaries at full lock (fields *_lock) and the linkage
%   state at straight-ahead and full lock (for plotting).

if nargin < 2, nPts = 301; end
S = P.steer;
uMax  = S.rackTravelMax;
theta = linspace(0, uMax/S.rp, nPts)';           % steering-wheel angle, left
u     = S.rackSign*S.rp*theta;
K     = steering_kinematics(P, u);
ok    = K.valid;
if ~all(ok)
    warning('ackermann_analysis:toggle', ...
        'Linkage reaches toggle before full rack travel; results truncated.');
end
theta = theta(ok);  dI = K.dL(ok);  dO = K.dR(ok);   % inner = left, outer = right

A.theta_deg = rad2deg(theta);
A.inner_deg = rad2deg(dI);
A.outer_deg = rad2deg(dO);
L = P.veh.L;  b0 = S.b0;
diAck = atan2(1, cot(dO) - b0/L);
diAck(dO <= 0) = 0;
A.innerAck_deg = rad2deg(diAck);
A.pctAck = 100*(dI - dO)./(diAck - dO);
A.pctAck(rad2deg(dO) < 1) = NaN;                 % undefined near centre
dm = 0.5*(dI + dO);
A.ratio = gradient(theta)./gradient(dm);
A.Rout  = L./sin(dO);                            % outer front contact patch
A.Rout(dO <= 0) = Inf;

A.theta_lock_deg = A.theta_deg(end);
A.inner_lock_deg = A.inner_deg(end);
A.outer_lock_deg = A.outer_deg(end);
A.pctAck_lock    = A.pctAck(end);
A.Rout_lock      = A.Rout(end);
A.ratio_centre   = A.ratio(2);
A.Kcentre = steering_kinematics(P, 0);
A.Klock   = steering_kinematics(P, S.rackSign*S.rp*theta(end));
end
