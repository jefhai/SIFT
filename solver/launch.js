// The normal drop API takes one downward speed in m/s. A continuous
// dispenser can also supply one speed per grain in the same upload.
export function launchVelocities(count,speed,scale=1,flag=0) {
  const perGrain=speed instanceof Float32Array;
  if (perGrain ? speed.length!==count : !Number.isFinite(speed) || speed<0)
    throw RangeError('Expected a nonnegative speed or one speed per grain');
  const v=new Float32Array(4*count);
  for (let i=0;i<count;i++) {
    const down=perGrain ? speed[i] : speed;
    if (perGrain && (!Number.isFinite(down) || down<0))
      throw RangeError('Invalid downward speed in grain upload');
    v[4*i+1]=-down*scale;
    v[4*i+3]=flag;
  }
  return v;
}
