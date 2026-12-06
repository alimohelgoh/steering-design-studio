function [Fy0, Mz0, out] = mf_tyre_lateral(T, alpha, Fz, gam)
%MF_TYRE_LATERAL  Pacejka Magic Formula 5.2, pure side slip (paper §3.5).
%
%   [Fy0, Mz0, out] = MF_TYRE_LATERAL(T, alpha, Fz, gamma)
%     T      tyre coefficient structure (see STEERING_PARAMS / READ_TIR)
%     alpha  slip angle [rad]   (arrays allowed, implicit expansion)
%     Fz     vertical load [N]  (>= 0)
%     gamma  inclination angle [rad]
%
%   Implements eqs (46)-(71) of the paper, written in the standard form of
%   Pacejka, Tire and Vehicle Dynamics (2012), §4.3.2.  Typographical slips
%   in the printed equations were corrected against that reference:
%     - eq (49): last scaling factor is lambda_muy (not lambda_Vy)
%     - eq (52): Ky = pKy1*Fz0'*sin(2*atan(Fz/(pKy2*Fz0')))*(1-pKy3|gy|)*lKy
%     - eq (66): uses R0/Fz0' and lambda_t
%     - eq (68): factor is (2/pi)*atan(Bt*Ct*alpha_t)
%
%   Sign convention: positive alpha -> positive Fy0; Mz0 = -t*Fy0 + Mzr
%   (aligning, i.e. opposes alpha).  If T.ISO_W_SIGN is true the
%   coefficients are evaluated with the ISO-W slip sign and mapped back.
%
%   out returns the intermediate quantities (t, Mzr, Dy, By, Ky, ...).

if nargin < 4, gam = 0; end
s = 1;
if isfield(T, 'ISO_W_SIGN') && T.ISO_W_SIGN, s = -1; end
alpha = s*alpha;

Fz  = max(Fz, 0);
Fz0 = T.FNOMIN;  R0 = T.UNLOADED_RADIUS;
Fz0p = Fz0*T.LFZO;                                         % (46)
dfz  = (Fz - Fz0p)./Fz0p;                                  % (47)
gy   = gam*T.LGAY;
SHy  = (T.PHY1 + T.PHY2*dfz)*T.LHY + T.PHY3*gy;            % (48)
SVy  = Fz.*((T.PVY1 + T.PVY2*dfz)*T.LVY + ...
            (T.PVY3 + T.PVY4*dfz).*gy)*T.LMUY;             % (49)
ay   = alpha + SHy;                                        % (50)
Cy   = T.PCY1*T.LCY;                                       % (51)
Ky   = abs(T.PKY1)*Fz0p.*sin(2*atan(Fz./(T.PKY2*Fz0p))) ...
       .*(1 - T.PKY3*abs(gy))*T.LKY;                       % (52)
muy  = (T.PDY1 + T.PDY2*dfz).*(1 - T.PDY3*gy.^2)*T.LMUY;   % (53)
Dy   = muy.*Fz;                                            % (54)
By   = Ky./(Cy*Dy + eps);                                  % (55)
Ey   = (T.PEY1 + T.PEY2*dfz).*(1 - (T.PEY3 + T.PEY4*gy).*sign(ay))*T.LEY; % (56)
Ey   = min(Ey, 1);                                         % MF validity
Fy0  = Dy.*sin(Cy*atan(By.*ay - Ey.*(By.*ay - atan(By.*ay)))) + SVy;   % (57)

% ---------------------------------------------------------- aligning torque
gz   = gam*T.LGAZ;                                         % (58)
Ct   = T.QCZ1;                                             % (59)
SHt  = T.QHZ1 + T.QHZ2*dfz + (T.QHZ3 + T.QHZ4*dfz).*gz;    % (60)
SHf  = SHy + SVy./(Ky + eps);                              % (61)
ar   = alpha + SHf;                                        % (62)
at   = alpha + SHt;                                        % (63)
Bt   = (T.QBZ1 + T.QBZ2*dfz + T.QBZ3*dfz.^2) ...
       .*(1 + T.QBZ4*gz + T.QBZ5*abs(gz))*T.LKY/T.LMUY;    % (64)
Br   = T.QBZ9*T.LKY/T.LMUY + T.QBZ10*By*Cy;                % (65)
Dt   = Fz.*(T.QDZ1 + T.QDZ2*dfz).*(1 + T.QDZ3*gz + T.QDZ4*gz.^2) ...
       *(R0/Fz0p)*T.LTR;                                   % (66)
Dr   = Fz.*((T.QDZ6 + T.QDZ7*dfz)*T.LRES + ...
            (T.QDZ8 + T.QDZ9*dfz).*gz)*R0*T.LMUY;          % (67)
Et   = (T.QEZ1 + T.QEZ2*dfz + T.QEZ3*dfz.^2) ...
       .*(1 + (T.QEZ4 + T.QEZ5*gz)*(2/pi).*atan(Bt*Ct.*at)); % (68)
Et   = min(Et, 1);
Mzr  = Dr.*cos(atan(Br.*ar)).*cos(alpha);                  % (69)
t    = Dt.*cos(Ct*atan(Bt.*at - Et.*(Bt.*at - atan(Bt.*at)))).*cos(alpha); % (70)
Mz0  = -t.*Fy0 + Mzr;                                      % (71)

if s < 0, Fy0 = -Fy0; Mz0 = -Mz0; end

if nargout > 2
    out = struct('t', t, 'Mzr', Mzr, 'Dy', Dy, 'By', By, 'Cy', Cy, ...
                 'Ey', Ey, 'Ky', Ky, 'SHy', SHy, 'SVy', SVy, 'dfz', dfz);
end
end
