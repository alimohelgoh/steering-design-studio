function R = simulate_maneuver(P)
%SIMULATE_MANEUVER  Time simulation of the steering manoeuvre in P.man.
%
%   R = SIMULATE_MANEUVER(P) integrates the vehicle model with ODE45 and
%   evaluates every steering-system signal on a uniform time grid
%   (P.man.dt).  See EVALUATE_VEHICLE for the model and outputs.

tOut = (0:P.man.dt:P.man.tEnd)';
x0   = [0, 0, 0];
opts = odeset('RelTol', 1e-6, 'AbsTol', 1e-8, 'MaxStep', 0.01);
f    = @(t, x) ode_rhs(t, x, P);
[tt, X] = ode45(f, tOut, x0, opts);
R = evaluate_vehicle(tt, X, P);
R.P = P;
end

function dx = ode_rhs(t, x, P)
R  = evaluate_vehicle(t, x(:)', P);
dx = R.dx(:);
end
