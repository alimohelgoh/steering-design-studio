function [th, thDot] = steer_profile(t, man)
%STEER_PROFILE  Steering-wheel angle input [rad] and rate [rad/s].
%
%   man.type = 'paper' : smooth ramp to man.amp_deg, hold, smooth return
%                        (reproduces paper Fig. 13, 0 -> 70 deg -> 0)
%            = 'sine'  : man.amp_deg * sin(2*pi*man.freq*t)   (L and R)
%            = 'ramp'  : slow linear ramp to man.amp_deg over the run
%                        (quasi-steady steering-torque gradient)

A  = deg2rad(man.amp_deg);
t  = t(:);
th = zeros(size(t));  thDot = th;
switch lower(man.type)
    case 'paper'
        t1 = man.tRise;  t2 = t1 + man.tHold;  t3 = t2 + man.tFall;
        i1 = t < t1;
        th(i1)    = A*0.5*(1 - cos(pi*t(i1)/t1));
        thDot(i1) = A*0.5*pi/t1*sin(pi*t(i1)/t1);
        i2 = t >= t1 & t < t2;
        th(i2) = A;
        i3 = t >= t2 & t < t3;
        tau = t(i3) - t2;
        th(i3)    = A*0.5*(1 + cos(pi*tau/man.tFall));
        thDot(i3) = -A*0.5*pi/man.tFall*sin(pi*tau/man.tFall);
    case 'sine'
        w = 2*pi*man.freq;
        th = A*sin(w*t);  thDot = A*w*cos(w*t);
    case 'ramp'
        th = A*min(t/man.tEnd, 1);  thDot = A/man.tEnd*(t < man.tEnd);
    otherwise
        error('steer_profile:type', 'Unknown manoeuvre type "%s".', man.type);
end
end
