    function roundedImage(ctx, x, y, width, height, radius) {
        ctx.beginPath();
        ctx.moveTo(x + radius, y);
        ctx.lineTo(x + width - radius, y);
        ctx.quadraticCurveTo(x + width, y, x + width, y + radius);
        ctx.lineTo(x + width, y + height - radius);
        ctx.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
        ctx.lineTo(x + radius, y + height);
        ctx.quadraticCurveTo(x, y + height, x, y + height - radius);
        ctx.lineTo(x, y + radius);
        ctx.quadraticCurveTo(x, y, x + radius, y);
        ctx.closePath();
    }

    export function Flower(context, img, centerX, centerY, radius, flowerPetalsData, styleParams = {widthToLengthRatio: 1.0, symmetryFactor: 1.0}){
        this.context = context;
        this.centerX = centerX;
        this.centerY = centerY;
        this.radius = radius;
        this.img = img;

        this.flowerPetalsData = flowerPetalsData;
        this.symmetryFactor = styleParams.symmetryFactor;
        this.numPetals = Object.keys(flowerPetalsData).length;
        this.petalWidth = 2*Math.PI / this.numPetals * radius * styleParams.widthToLengthRatio;
    }

    Flower.prototype.calcWidth = function(length) {
        return 2*Math.PI / this.numPetals * length * this.widthToLengthRatio;
    }

    Flower.prototype.getAffineTransform = function(scale=1.0) {
        return new DOMMatrix([
            scale, 0.0,
            0.0, scale,
            this.centerX, this.centerY,
        ]);
    }
    
    Flower.prototype.petal = function (angle) {
        const [dx,dy] = [Math.cos(angle),Math.sin(angle)];
        const [nx,ny] = [-Math.sin(angle),Math.cos(angle)];

        const s = this.symmetryFactor;
        const length = this.radius;
        const width = this.petalWidth;

        return new Path2D(`M 0 0 
                Q ${dx*length*s+nx*width/2} ${dy*length*s+ny*width/2} ${dx*length} ${dy*length}
                Q ${dx*length*s-nx*width/2} ${dy*length*s-ny*width/2} 0 0 Z`);
    }
  
            
    Flower.prototype.draw = function(){
        const imgRadius = this.radius * 1;
        const labels = Object.keys(this.flowerPetalsData);
        
        for (let n = 0; n < this.numPetals; n++) {
            const angle = 2 * Math.PI * n / this.numPetals;
            const petalData = this.flowerPetalsData[labels[n]];

            let v = (x) => {
                if (x <= .05) {
                    return 0;
                }
                if (x <= .25) {
                    return .6;
                }
                if (x <= .5) {
                    return .75;
                }
                if (x <= .95) {
                    return .85;
                }
                return 1;
            };

            let outerPetalPath = new Path2D();
            outerPetalPath.addPath(this.petal(angle), this.getAffineTransform(1.0));

            let innerPetalPath = new Path2D();
            innerPetalPath.addPath(this.petal(angle), this.getAffineTransform(v(petalData.relValue)));

            this.context.lineWidth = 1;
            //this.context.fillStyle = petalData.color + '11';
            this.context.fillStyle = '#bbbbbb';
            this.context.strokeStyle = '#dddddd';
            this.context.fill(outerPetalPath);
            this.context.stroke(outerPetalPath);

            this.context.fillStyle = petalData.color + 'ff';
            this.context.fill(innerPetalPath);
        }
        this.context.save()
        roundedImage(this.context, this.centerX-imgRadius/2, this.centerY-imgRadius/2, imgRadius, imgRadius, imgRadius * 0.55);
        this.context.clip();
        this.context.drawImage(this.img, this.centerX-imgRadius/2, this.centerY-imgRadius/2, imgRadius, imgRadius);
        this.context.restore();
    }