package app.qingyan.voice;

import java.util.Arrays;

/** 16 kHz PCM16. Same decision thresholds and 50% overlap as frontend.py. */
final class AudioFront {
    private static final int HOP=256, N=2*HOP;
    private static final double[] WINDOW=new double[N], COS=new double[HOP], SIN=new double[HOP];

    static {
        for(int i=0;i<N;i++) WINDOW[i]=Math.sin(Math.PI*(i+0.5)/N);
        for(int i=0;i<HOP;i++) {
            COS[i]=Math.cos(2*Math.PI*i/N);
            SIN[i]=Math.sin(2*Math.PI*i/N);
        }
    }

    static int parts(int samples) {
        // Short inputs can have too few spectrogram frames for a CED patch.
        return samples<5120?0:(samples+143999)/144000;
    }

    static boolean onlyLaugh(double laugh, double voice) {
        return voice<0.36 && laugh>=0.12 && laugh>0.9*voice;
    }

    static long[] powers(short[] pcm,int n) {
        long[] levels=new long[n/320];
        for(int i=0;i<levels.length;i++) {
            long sum=0;
            for(int k=i*320;k<(i+1)*320;k++) sum+=pcm[k]*pcm[k];
            levels[i]=sum;
        }
        Arrays.sort(levels);
        return levels;
    }

    static void prepare(short[] pcm,int n) {
        long[] p=powers(pcm,n);
        int m=p.length;
        if(m>=20) {
            long low=p[m*5/100],mid=p[m*15/100],high=p[m*90/100];
            if(low>=320*4*4 && mid<=1.25*low && low>=0.004*high && high>=1.8*mid)
                suppress(pcm,n);
        }
        Session.boost(pcm,n);
    }

    // Radix-2 FFT. Inverse normalization is applied during overlap-add.
    private static void fft(double[] re,double[] im,boolean inverse) {
        for(int i=1,j=0;i<N;i++) {
            int bit=N/2;
            for(; (j&bit)!=0;bit>>=1) j^=bit;
            j^=bit;
            if(i<j) {
                double a=re[i], b=im[i];
                re[i]=re[j]; im[i]=im[j];
                re[j]=a; im[j]=b;
            }
        }
        for(int span=2;span<=N;span*=2) {
            int half=span/2;
            for(int base=0;base<N;base+=span) {
                for(int k=0;k<half;k++) {
                    int i=base+k,j=i+half,w=k*(N/span);
                    double c=COS[w],s=inverse?SIN[w]:-SIN[w];
                    double a=c*re[j]-s*im[j],b=c*im[j]+s*re[j];
                    re[j]=re[i]-a; im[j]=im[i]-b;
                    re[i]+=a; im[i]+=b;
                }
            }
        }
    }

    private static void frame(short[] pcm,int n,int start,double[] re,double[] im) {
        for(int k=0;k<N;k++) {
            int pos=start+k;
            re[k]=pos<0 || pos>=n ? 0 : pcm[pos]*WINDOW[k];
        }
        Arrays.fill(im,0);
        fft(re,im,false);
    }

    private static void suppress(short[] pcm,int n) {
        // Estimate the noise spectrum from the quietest eighth of full windows.
        int count=(n+HOP-1)/HOP-1;
        double[] power=new double[count];
        Integer[] order=new Integer[count];
        for(int i=0;i<count;i++) {
            order[i]=i;
            for(int k=0;k<N && i*HOP+k<n;k++) {
                double value=pcm[i*HOP+k]*WINDOW[k];
                power[i]+=value*value;
            }
        }
        Arrays.sort(order,(a,b)->Double.compare(power[a],power[b]));
        double[] re=new double[N], im=new double[N], noise=new double[N],out=new double[n];
        int selected=Math.max(1,count/8);
        for(int i=0;i<selected;i++) {
            frame(pcm,n,order[i]*HOP,re,im);
            for(int k=0;k<N;k++) noise[k]+=(re[k]*re[k]+im[k]*im[k])/selected;
        }
        for(int start=-HOP;start<n;start+=HOP) {
            frame(pcm,n,start,re,im);
            for(int k=0;k<N;k++) {
                double energy=re[k]*re[k]+im[k]*im[k];
                double gain=Math.max(0.30,energy/(energy+2*noise[k]+0.001));
                re[k]*=gain; im[k]*=gain;
            }
            fft(re,im,true);
            for(int k=Math.max(0,-start);k<N && k+start<n;k++) out[k+start]+=re[k]*WINDOW[k]/N;
        }
        for(int i=0;i<n;i++) pcm[i]=(short)Math.max(-32768,Math.min(32767,Math.round(out[i])));
    }
}
