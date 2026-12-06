function G = kingpin_geometry(kp)
%KINGPIN_GEOMETRY  Kingpin-axis position relative to the tyre contact point.
%
%   G = KINGPIN_GEOMETRY(kp) implements eqs (15), (16) and (23) of the paper
%   and adds the 3-D unit vectors of the kingpin axes used by the exact
%   moment formulation.
%
%   Fields of G:
%     n       mechanical trail at ground  = r*tan(caster) + dx      [m]
%     rs      scrub radius at ground      = dy - r*tan(KPI)         [m]
%     alphaM  angle of lM arm to the Y axis (eq 15)                 [rad]
%     lM      contact point to KP ground point (eq 16)              [m]
%     betaZ   angle between Z axis and kingpin axis (eq 23)         [rad]
%     uL, uR  unit vectors along the left / right kingpin axes (up) [-]
%     rL0,rR0 contact point relative to KP ground point, straight   [m]

lam = deg2rad(kp.kpi_deg);
ups = deg2rad(kp.caster_deg);
if lam < 0 || ups < 0
    error('kingpin_geometry:sign', ...
        'KPI and caster must be positive (model restriction, paper §1).');
end

G.lambda = lam;
G.upsilon = ups;
G.n  = kp.r*tan(ups) + kp.dx;                 % numerator of eq (15)
G.rs = kp.dy - kp.r*tan(lam);                 % denominator of eq (15)
G.alphaM = atan2(G.n, G.rs);                  % eq (15)
G.lM     = hypot(G.n, G.rs);                  % eq (16)
G.betaZ  = atan(sqrt(tan(ups)^2 + tan(lam)^2));   % eq (23)

% Kingpin axis direction (pointing up): top leans rearward (caster) and
% inboard (KPI).  Left wheel sits at +y, right wheel at -y.
uL = [-tan(ups), -tan(lam), 1];  G.uL = uL/norm(uL);
uR = [-tan(ups),  tan(lam), 1];  G.uR = uR/norm(uR);

% Contact point relative to the KP ground point: behind it by the trail
% and outboard of it by the scrub radius.
G.rL0 = [-G.n,  G.rs, 0];
G.rR0 = [-G.n, -G.rs, 0];
end
