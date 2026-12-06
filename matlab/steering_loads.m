function S = steering_loads(P, K, MzL, MzR, thetaDot)
%STEERING_LOADS  Tie-rod forces, rack force and steering-wheel torque.
%
%   S = STEERING_LOADS(P, K, MzL, MzR, thetaDot)
%     K          kinematic state from STEERING_KINEMATICS (n samples)
%     MzL, MzR   moment of the ground on each wheel about the steering axis,
%                planar equivalent about Z (KINGPIN_MOMENTS ... .Z)   [N m]
%     thetaDot   steering-wheel rate [rad/s] (optional; only used to decide
%                whether rack & pinion losses add to or relieve the driver)
%
%   Generalised form of paper eqs (74)-(89) valid for both layouts and both
%   turn directions.  For each wheel, moment equilibrium of the upright
%   about the kingpin point K in the XY plane gives the tie-rod force
%
%       T = -M_Z / [ (A - K) x e ]_z ,   e = (J - A)/|J - A|      (74)-(75)
%
%   (T > 0 tension).  The rack receives -T*e at joint J; its axial (y)
%   component is the rack force from that wheel, eq (76)/(79).  The total
%   rack force (80) is reacted by the pinion, so the driver torque is
%
%       T_sw = -F_rack * dU/dtheta = -F_rack * rackSign * Dp/2     (81)
%
%   divided (or multiplied) by the rack & pinion efficiency.
%
%   Output S (n x 1):
%     TL, TR         tie-rod axial force, + = tension              [N]
%     FrL, FrR       rack axial force from left / right wheel      [N]
%     Frack          total rack axial force (+ = pushes rack to +y)[N]
%     Tsw            steering-wheel torque the driver must apply   [N m]
%                    (+ = CCW, same sign as a left turn)
%     armL, armR     effective tie-rod lever arm about kingpin     [m]

if nargin < 5 || isempty(thetaDot), thetaDot = zeros(size(MzL)); end
St = P.steer;

[TL, FrL, armL] = side_loads(K.KL, K.AL, K.JL, MzL(:));
[TR, FrR, armR] = side_loads(K.KR, K.AR, K.JR, MzR(:));

Frack = FrL + FrR;
Tsw0  = -Frack * St.rackSign * St.rp;
% rack & pinion efficiency: driver supplies the losses when he is doing
% positive work, the system loses energy when it back-drives the wheel.
drv = Tsw0 .* thetaDot(:) >= 0;
Tsw = Tsw0;
Tsw(drv)  = Tsw0(drv) / St.eta;
Tsw(~drv) = Tsw0(~drv) * St.eta;

S = struct('TL', TL, 'TR', TR, 'FrL', FrL, 'FrR', FrR, 'Frack', Frack, ...
           'Tsw', Tsw, 'Tsw_ideal', Tsw0, 'armL', armL, 'armR', armR);
end

% -------------------------------------------------------------------------
function [T, Fr, arm] = side_loads(Kp, A, J, Mz)
a   = A - Kp;                                % steering arm vector
e   = J - A;  e = e ./ sqrt(sum(e.^2, 2));    % tie-rod unit vector (A -> J)
arm = a(:,1).*e(:,2) - a(:,2).*e(:,1);       % [(A-K) x e]_z
T   = -Mz ./ arm;                            % tie-rod tension
Fr  = -T .* e(:,2);                          % axial force on the rack
end
