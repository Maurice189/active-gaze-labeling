import * as d3 from 'd3';

function gauss_kernel_1d(dim){
    const GAUSSKERN = 6.0;
    var sigma = dim / GAUSSKERN;

    var sqrtSigmaPi2 = Math.sqrt(Math.PI*2.0)*sigma;
    var s2 = 2.0 * sigma * sigma;
    var sum = 0.0;
    
    var kernel = new Float32Array(dim - !(dim & 1)); // Make it odd number
    const half = parseInt(kernel.length / 2);
    for (var j = 0, i = -half; j < kernel.length; i++, j++) 
    {
        kernel[j] = Math.exp(-(i*i)/(s2)) / sqrtSigmaPi2;
        sum += kernel[j];
    }
    // Normalize the gaussian kernel to prevent image darkening/brightening
    for (var i = 0; i < dim; i++) {
        kernel[i] /= sum;
    }
    return kernel;
}

export function fix2color(clusterDef) {
    var assignment = {};
    
    for (const group of Object.values(clusterDef)) {
        const color = Array(parseInt(group.color.substr(1, 2), 16), 
                            parseInt(group.color.substr(3, 2), 16),
                            parseInt(group.color.substr(5, 2), 16), 
                            255);
        for (const fid of group.assigned) {
            assignment[fid] = color;
        }
    }
    return assignment;
}

function rgb2hsl(r,g,b) {
  let v=Math.max(r,g,b), c=v-Math.min(r,g,b), f=(1-Math.abs(v+v-c-1)); 
  let h= c && ((v==r) ? (g-b)/c : ((v==g) ? 2+(b-r)/c : 4+(r-g)/c)); 
  return [60*(h<0?h+6:h), f ? c/f : 0, (v+v-c)/2];
}

function hsl2rgb(h,s,l) 
{
   let a=s*Math.min(l,1-l);
   let f= (n,k=(n+h/30)%12) => l - a*Math.max(Math.min(k-3,9-k,1),-1);
   return [f(0),f(8),f(4)];
}  

function normalize_lightness(srcData, dstData) {
    let maxLightness = 0;

    for (let pidx = 0; pidx < srcData.length; pidx += 4) {
        const hsl = rgb2hsl(srcData[pidx+0] / 255., srcData[pidx+1] / 255., srcData[pidx+2] / 255.);
        maxLightness = Math.max(maxLightness, hsl[2]);
    } 

    console.log(maxLightness);

    for (let pidx = 0; pidx < srcData.length; pidx += 4) {
        const hsl = rgb2hsl(srcData[pidx+0] / 255., srcData[pidx+1] / 255., srcData[pidx+2] / 255.);
        const rgb = hsl2rgb(hsl[0], hsl[1], hsl[2] / maxLightness);

        dstData[pidx+0] = parseInt(255*rgb[0]);
        dstData[pidx+1] = parseInt(255*rgb[1]);
        dstData[pidx+2] = parseInt(255*rgb[2]);
        dstData[pidx+3] = srcData[pidx+3];
    } 
}


export function createDensityMap(samples, fids, kernel_size, width, height, zero_padding) {
    const mask_1d = gauss_kernel_1d(kernel_size);
    const ksh = parseInt(kernel_size / 2);

    const out_width = width + 2*zero_padding;
    const out_height = height + 2*zero_padding;

    let bufferData = new Float32Array(out_width*out_height);

    for (const fid of fids) {
        const positions = samples[fid].positions;

        for (let idx = 0; idx < positions.length; idx++) {
            const xp = parseInt(width*positions[idx][0]) + zero_padding;
            const yp = parseInt(height*positions[idx][1]) + zero_padding;

            for (let kx = -ksh; kx <= ksh; kx++) {
                for (let ky = -ksh; ky <= ksh; ky++) {
                    const pidx = xp + kx + out_width*(yp+ky);
                    const weight = mask_1d[kx+ksh] * mask_1d[ky+ksh];
                    bufferData[pidx] += weight;
                }
            }
        }
    }
    return bufferData;
}

function euclidean2D(p1, p2) {
    return Math.sqrt(Math.pow(p1[0]-p2[0], 2) + Math.pow(p1[1]-p2[1], 2));
}

export function createDensityMap2(samples, fids, kernel_size, width, height, zero_padding) {
    const mask_1d = gauss_kernel_1d(kernel_size);
    const ksh = parseInt(kernel_size / 2);

    const out_width = width + 2*zero_padding;
    const out_height = height + 2*zero_padding;

    let bufferData = new Float32Array(out_width*out_height);

    for (const fid of fids) {
        const positions = samples[fid].positions;
        const distances = samples[fid].distances;

        for (let idx = 0; idx < positions.length; idx++) {
            const xp = parseInt(width*positions[idx][0]) + zero_padding;
            const yp = parseInt(height*positions[idx][1]) + zero_padding;

            const distWeight = distances[idx] > 0.05 ? 3.0 : 0;

            for (let kx = -ksh; kx <= ksh; kx++) {
                for (let ky = -ksh; ky <= ksh; ky++) {
                    const pidx = xp + kx + out_width*(yp+ky);
                    const weight = mask_1d[kx+ksh] * mask_1d[ky+ksh] * distWeight;
                    bufferData[pidx] += weight;
                }
            }
        }
    }
    return bufferData;
}

function sigmoid(x, k) {
    return 1. / (1. + Math.exp(-k*x));
}

function clamp(x, a, b) {
    return Math.max(Math.min(x, b), a);
}

/*
export function multiColoredDensity(data, coloredDensities, num_pixels) {
    const colors = Object.keys(coloredDensities);
    const densities = Object.values(coloredDensities);
    const numDensities = densities.length;

    for (let pidx = 0; pidx < num_pixels; pidx++) {
        let pairwiseOverlap = 0.0;
        let accumDensity = 0.0;
        let maxdensIdx = 0;
        let colorRGB;
        let alpha;

        for (let i = 0; i < numDensities; i++) {
            accumDensity += densities[i][pidx];
            maxdensIdx = densities[i][pidx] > densities[maxdensIdx][pidx] ? i : maxdensIdx;
            for (let j = i+1; j < numDensities; j++) {
                pairwiseOverlap += Math.sqrt(densities[i][pidx] * densities[j][pidx]);
            }
        }

        pairwiseOverlap /= .5 * numDensities * (numDensities+1)

        if (pairwiseOverlap > 0.0001) {
            colorRGB = '#ffffff';
            alpha = Math.sqrt(pairwiseOverlap) + .125;
        }
        else {
            colorRGB = colors[maxdensIdx];
            alpha = accumDensity;
        }

        colorRGB = d3.color(colorRGB);

        data[4*pidx+0] = parseInt(colorRGB.r * accumDensity);
        data[4*pidx+1] = parseInt(colorRGB.g * accumDensity);
        data[4*pidx+2] = parseInt(colorRGB.b * accumDensity);
        data[4*pidx+3] = parseInt(255 * alpha);
    } 
}
*/

export function multiColoredDensity(data, coloredDensities, num_pixels) {
    const colors = Object.keys(coloredDensities);
    const densities = Object.values(coloredDensities);
    const numDensities = densities.length;

    for (let pidx = 0; pidx < num_pixels; pidx++) {
        let accumDensity = 0.0;
        let maxdensIdx = 0;

        for (let i = 0; i < numDensities; i++) {
            accumDensity += densities[i][pidx];
            maxdensIdx = densities[i][pidx] > densities[maxdensIdx][pidx] ? i : maxdensIdx;
        }

        const colorRGB = d3.color(colors[maxdensIdx]);

        data[4*pidx+0] = parseInt(colorRGB.r * accumDensity);
        data[4*pidx+1] = parseInt(colorRGB.g * accumDensity);
        data[4*pidx+2] = parseInt(colorRGB.b * accumDensity);
        data[4*pidx+3] = parseInt(255 * accumDensity);
    } 
}

function complementaryColor(hex_color) {
    const decimal = parseInt(hex_color.substring(1), 16);
    const inverse = decimal ^ 0xffffff;
    return "#" + inverse.toString(16).slice(-6);
}


export function overlapMap(data, coloredDensities, num_pixels, colorScale, overlapThreshold = 0.005) {
    const colors = Object.keys(coloredDensities);
    const densities = Object.values(coloredDensities);
    const numDensities = densities.length;

    for (let pidx = 0; pidx < num_pixels; pidx++) {
        let pairwiseOverlap = 0.0;
        let maxdensIdx = 0;

        for (let i = 0; i < numDensities; i++) {
            maxdensIdx = densities[i][pidx] > densities[maxdensIdx][pidx] ? i : maxdensIdx;
            for (let j = i+1; j < numDensities; j++) {
                pairwiseOverlap += Math.sqrt(densities[i][pidx] * densities[j][pidx]);
            }
        }

        pairwiseOverlap /= .5 * numDensities * (numDensities+1)

        if (pairwiseOverlap > overlapThreshold) {
            let alpha = Math.sqrt(Math.sqrt(pairwiseOverlap));
            let colorRGB = colorScale(1-alpha);
            //colorRGB = d3.interpolateOrRd(alpha);
            colorRGB = d3.color(colorRGB);

            data[4*pidx+0] = parseInt(colorRGB.r * alpha);
            data[4*pidx+1] = parseInt(colorRGB.g * alpha);
            data[4*pidx+2] = parseInt(colorRGB.b * alpha);
            data[4*pidx+3] = parseInt((255 * alpha) + 180);
        }
    } 
}

export function encodedDensity2(data, density, colorScale) {
    for (let pidx = 0; pidx < density.length; pidx++) {
        const ratio = sigmoid(density[pidx] - 0.5, 15);
        let rgb = colorScale(ratio);

        rgb = rgb.substring(4, rgb.length-1)
        .replace(/ /g, '')
        .split(',');

        data[4*pidx+0] = parseInt(rgb[0]);
        data[4*pidx+1] = parseInt(rgb[1]);
        data[4*pidx+2] = parseInt(rgb[2]);
        //data[4*pidx+3] = parseInt(128);
        data[4*pidx+3] = parseInt(255*density[pidx]*15);
    } 

}

export function encodedDensity(data, density_1, density_2, colorScale) {
    for (let pidx = 0; pidx < density_1.length; pidx++) {
        const sumDens = density_1[pidx] + density_2[pidx];
        const diff = Math.abs(density_1[pidx] - density_2[pidx]);
        const ratio = sigmoid(diff - 0.5, 1);
        let rgb = colorScale(ratio);

        rgb = rgb.substring(4, rgb.length-1)
        .replace(/ /g, '')
        .split(',');

        data[4*pidx+0] = parseInt(rgb[0]);
        data[4*pidx+1] = parseInt(rgb[1]);
        data[4*pidx+2] = parseInt(rgb[2]);
        data[4*pidx+3] = parseInt(255*sumDens);
    } 

}

export function drawHeatmap_2(ctx, samples, shown_fids, color_assignment, kernel_size, width, height, uncertaintyEnabled) {
    const mask_1d_1 = gauss_kernel_1d(kernel_size);
    const ksh_1 = parseInt(kernel_size / 2);

    const mask_1d_2 = gauss_kernel_1d(kernel_size / 2);
    const ksh_2 = parseInt(kernel_size / 4);

    const pixel_count = (width+kernel_size) * (height+kernel_size) * 4;

    let bufferData = new Float32Array(pixel_count);

    for (const fid of Object.keys(samples)) {
        const color = color_assignment[fid];
        //const end = uncertaintyEnabled ? samples[fid].positions.length - 1 : 1;
        const end = samples[fid].positions.length - 1;

        let idx = 0;
        const globalAlpha = shown_fids.includes(fid) ? 1.0 : 0.3;

        for (const xy of samples[fid].positions.slice(0, end)) {
            const xp = parseInt(width*xy[0]) + ksh_1;
            const yp = parseInt(height*xy[1]) + ksh_1;
            
            if (idx % 6 === 0) {
                for (let kx = -ksh_1; kx < ksh_1+1; kx++) {
                    for (let ky = -ksh_1; ky < ksh_1+1; ky++) {
                        const pidx = ((xp+kx)+(yp+ky)*(width+kernel_size))*4;
                        const weight = mask_1d_1[kx+ksh_1] * mask_1d_1[ky+ksh_1];

                        bufferData[pidx+0] += color[0]*weight;
                        bufferData[pidx+1] += color[1]*weight;
                        bufferData[pidx+2] += color[2]*weight;
                        bufferData[pidx+3] += color[3]*weight*globalAlpha;
                    }
                }
            }
            else {
                for (let kx = -ksh_2; kx < ksh_2+1; kx++) {
                    for (let ky = -ksh_2; ky < ksh_2+1; ky++) {
                        const pidx = ((xp+kx)+(yp+ky)*(width+kernel_size))*4;
                        const weight = mask_1d_2[kx+ksh_2] * mask_1d_2[ky+ksh_2];

                        bufferData[pidx+0] += 255*weight;
                        bufferData[pidx+3] += 8*globalAlpha;
                    }
                }
            }
            idx++;
        }
    }

    let bufferImg = ctx.createImageData(width+kernel_size, height+kernel_size);

    //normalize_lightness(bufferData, bufferImg.data);

    for (let pidx = 0; pidx < bufferImg.data.length; pidx++) {
        bufferImg.data[pidx] = bufferData[pidx];
    } 

    ctx.putImageData(bufferImg, 0, 0, ksh_1, ksh_1, width, height);
}

function removeElement(arr, element) {
    const index = arr.indexOf(element);
    if (index > -1) { // only splice array when item is found
        arr.splice(index, 1); // 2nd parameter means remove one item only
    }
    return arr;
}