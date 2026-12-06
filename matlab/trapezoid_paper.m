function psi = trapezoid_paper(P, phi)
%TRAPEZOID_PAPER  Closed-form outer -> inner wheel angle (paper eqs 1-14).
%
%   psi = TRAPEZOID_PAPER(P, phi) returns the inner-wheel angle psi [rad]
%   for an outer-wheel angle phi [rad] (right turn, magnitudes), using the
%   sine/cosine-rule formulation of the paper.
%
%   Correction applied: eqs (1) and (8) as printed contain cos(phi) in the
%   second bracket; the tie-rod length is a constant of the linkage and is
%   evaluated at the straight-ahead position, i.e. with cos(gamma).
%
%   This function is kept as a reference implementation; the model itself
%   uses STEERING_KINEMATICS (both turn directions).  RUN_TESTS checks that
%   the two agree.

S = P.steer;  b0 = S.b0;  h = S.h;  d = S.d;  p = S.p;  g = S.gamma;
ls = S.ls;
phi = phi(:);

switch lower(S.layout)
    case 'rear'                                           % eqs (1)-(7)
        alpha = asin((d - p*cos(g - phi)) / ls);          % (2)
        x     = b0 - p*sin(g - phi) - ls*cos(alpha) - h;  % (3)
        c     = sqrt(x.^2 + d^2);                         % (4)
        beta  = atan2(d, x);                              % (5)
        delta = acos((c.^2 + p^2 - ls^2) ./ (2*c*p));     % (6)
        psi   = pi/2 - beta - delta - g;                  % (7)
    case 'front'                                          % eqs (8)-(14)
        alpha = asin((d - p*cos(-g + phi)) / ls);         % (9)
        x     = b0 - p*sin(-g + phi) - ls*cos(alpha) - h; % (10)
        c     = sqrt(x.^2 + d^2);                         % (11)
        beta  = atan2(d, x);                              % (12)
        delta = acos((c.^2 + p^2 - ls^2) ./ (2*c*p));     % (13)
        psi   = beta + delta - g - pi/2;                  % (14)
end
psi = abs(psi);
end
