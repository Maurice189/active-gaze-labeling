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
    for (var i = 0; i < dim; i++) {
        kernel[i] /= sum;
    }
    return kernel;
}

function clamp(x, a, b) {
    return Math.max(Math.min(x, b), a);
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


export function multiColoredDensity(data, coloredDensities, num_pixels, intensity) {
    const colors = Object.keys(coloredDensities);
    const densities = Object.values(coloredDensities);
    const numDensities = densities.length;

    for (let pidx = 0; pidx < num_pixels; pidx++) {
        let max_dens_idx = 0;

        for (let i = 0; i < numDensities; i++) {
            if (densities[i][pidx] > densities[max_dens_idx][pidx]) {
                max_dens_idx = i;
            }
        }

        const max_dens = densities[max_dens_idx][pidx];
        //const max_dens = Math.sqrt(densities[max_dens_idx][pidx]);

        if (max_dens > 0) {
            //const alpha = Math.pow(max_dens, .25);
            const alpha = clamp(max_dens * intensity, 0, 1);
            const colorRGB = d3.color(colors[max_dens_idx]);

            data[4*pidx+0] = parseInt(colorRGB.r);
            data[4*pidx+1] = parseInt(colorRGB.g);
            data[4*pidx+2] = parseInt(colorRGB.b);
            data[4*pidx+3] = parseInt(255 * alpha);
        }
    } 
}


export function overlapMap(data, coloredDensities, num_pixels, colorScale, intensity=10) {
    const densities = Object.values(coloredDensities);
    const numDensities = densities.length;

    for (let pidx = 0; pidx < num_pixels; pidx++) {
        let pairwiseOverlap = 0.0;
        for (let i = 0; i < numDensities; i++) {
            for (let j = i+1; j < numDensities; j++) {
                const p = densities[i][pidx];
                const q = densities[j][pidx];
                pairwiseOverlap += Math.sqrt(p * q);
            }
        }

        if (pairwiseOverlap > 0) {
            const alpha = clamp(pairwiseOverlap * intensity, 0, 1);
            const colorRGB = d3.color(colorScale(alpha));

            data[4*pidx+0] = parseInt(colorRGB.r);
            data[4*pidx+1] = parseInt(colorRGB.g);
            data[4*pidx+2] = parseInt(colorRGB.b);
            data[4*pidx+3] = parseInt(255 * alpha);
        }
    } 
}