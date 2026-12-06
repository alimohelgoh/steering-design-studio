function K = steering_kinematics(P, u)
%STEERING_KINEMATICS  Planar rack-and-pinion steering trapezoid kinematics.
%
%   K = STEERING_KINEMATICS(P, u) returns the road-wheel angles produced by a
%   rack displacement u [m] (scalar or vector, positive towards +y = left).
%
%   The linkage is modelled in its base (XY) projection exactly as in §2 of
%   the paper (Figs 1-2).  Instead of the right-turn-only closed form
%   (eqs 1-14, see TRAPEZOID_PAPER) the loop-closure equation is solved for
%   each wheel independently:
%
%       | K_i + R(delta_i) * a_i0 - J_i(u) | = ls
%
%   (K: kingpin point, a_i0: static steering-arm vector, J: rack inner joint,
%   ls: tie-rod length).  It has the closed-form solution
%       delta = phi_w - theta0 +/- acos( (ls^2 - |w|^2 - p^2) / (2 p |w|) ),
%   w = K - J, which is valid for left AND right turns.  The assembly branch
%   is fixed by continuity with the straight-ahead position.
%
%   Output K (all angles in rad, positive = left/CCW):
%     dL, dR       road-wheel angles of left / right wheel
%     KL, KR       kingpin points [x y]           (constant)
%     AL, AR       steering-arm ball-joint points  (n x 2)
%     JL, JR       rack inner joints               (n x 2)
%     ls           tie-rod length
%     valid        false where the linkage cannot close (beyond toggle)

S  = P.steer;
u  = u(:);
p  = S.p;  g = S.gamma;  b0 = S.b0;  d = S.d;  h = S.h;

switch lower(S.layout)
    case 'rear',  sx = -1;  so = -1;  % rack behind axle, arm points inboard
    case 'front', sx =  1;  so =  1;  % rack ahead of axle, arm points outboard
end

KL = [0,  b0/2];   KR = [0, -b0/2];
aL0 = p*[sx*cos(g),  so*sin(g)];     % left arm: inboard is -y
aR0 = p*[sx*cos(g), -so*sin(g)];     % right arm: inboard is +y
JL0 = [sx*d,  h/2];  JR0 = [sx*d, -h/2];
ls  = norm(KL + aL0 - JL0);

JL = [sx*d*ones(size(u)),  h/2 + u];
JR = [sx*d*ones(size(u)), -h/2 + u];

[dL, okL] = solve_side(KL, aL0, JL, JL0, ls, p);
[dR, okR] = solve_side(KR, aR0, JR, JR0, ls, p);

K.dL = dL;  K.dR = dR;
K.KL = KL;  K.KR = KR;
K.AL = KL + [p*cos(atan2(aL0(2),aL0(1)) + dL), p*sin(atan2(aL0(2),aL0(1)) + dL)];
K.AR = KR + [p*cos(atan2(aR0(2),aR0(1)) + dR), p*sin(atan2(aR0(2),aR0(1)) + dR)];
K.JL = JL;  K.JR = JR;
K.ls = ls;
K.valid = okL & okR;
end

% -------------------------------------------------------------------------
function [delta, ok] = solve_side(Kp, a0, J, J0, ls, p)
theta0 = atan2(a0(2), a0(1));
% branch selection at straight ahead
w0  = Kp - J0;
c0  = (ls^2 - sum(w0.^2) - p^2) / (2*p*norm(w0));
phi0 = atan2(w0(2), w0(1));
cand = wrap(phi0 - theta0 + [1, -1]*acos(max(-1, min(1, c0))));
[~, ib] = min(abs(cand));
sgn = 3 - 2*ib;            % +1 for first branch, -1 for second

w   = Kp - J;              % n x 2
nw  = sqrt(sum(w.^2, 2));
c   = (ls^2 - nw.^2 - p^2) ./ (2*p*nw);
ok  = abs(c) <= 1;
c   = max(-1, min(1, c));
phi = atan2(w(:,2), w(:,1));
delta = wrap(phi - theta0 + sgn*acos(c));
delta(~ok) = NaN;
end

function a = wrap(a)
a = mod(a + pi, 2*pi) - pi;
end
