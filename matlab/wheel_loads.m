function Fz = wheel_loads(P, ax, ay, V)
%WHEEL_LOADS  Quasi-static vertical wheel loads [FL FR RL RR].
%
%   Fz = WHEEL_LOADS(P, ax, ay, V)
%     ax, ay  longitudinal / lateral acceleration of the CG [m/s^2]
%             (ay > 0 = turning LEFT -> load moves to the RIGHT wheels)
%     V       forward speed [m/s] (aerodynamic downforce)
%
%   Lateral load transfer per axle (Milliken, RCVD ch. 18):
%     dFz_f = m*ay/tf * [ (lr/L)*h_rcf + chi_f*(h - h_ra) ]
%     dFz_r = m*ay/tr * [ (lf/L)*h_rcr + (1-chi_f)*(h - h_ra) ]
%   with h_ra the roll-axis height under the CG.
%   Wheels that would unload completely are clipped at zero.

v  = P.veh;
m  = v.m;  g = v.g;  L = v.L;  lf = v.lf;  lr = v.lr;  h = v.h;
ax = ax(:);  ay = ay(:);  V = V(:).*ones(size(ay));

Fzf = m*g*lr/L/2;  Fzr = m*g*lf/L/2;                 % static, per wheel
Fa  = 0.5*v.rho*v.ClA*V.^2;                          % downforce
Fa_f = Fa*v.aeroBal/2;  Fa_r = Fa*(1 - v.aeroBal)/2;
dX  = m*ax*h/L/2;                                    % longitudinal, per wheel

hra = v.hrcf + (v.hrcr - v.hrcf)*lf/L;
dYf = m*ay/v.tf .* (lr/L*v.hrcf + v.chi_f*(h - hra));
dYr = m*ay/v.tr .* (lf/L*v.hrcr + (1 - v.chi_f)*(h - hra));

Fz = [Fzf + Fa_f - dX - dYf, ...   % FL
      Fzf + Fa_f - dX + dYf, ...   % FR
      Fzr + Fa_r + dX - dYr, ...   % RL
      Fzr + Fa_r + dX + dYr];      % RR
Fz = max(Fz, 0);
end
