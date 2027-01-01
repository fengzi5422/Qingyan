package app.qingyan.voice;

public final class PolicyTest {
    public static void main(String[] args) throws Exception {
        VoiceQueue queue=new VoiceQueue();
        java.util.concurrent.CountDownLatch busy=new java.util.concurrent.CountDownLatch(1);
        java.util.concurrent.CountDownLatch done=new java.util.concurrent.CountDownLatch(1);
        java.util.concurrent.CountDownLatch opened=new java.util.concurrent.CountDownLatch(1);
        try {
            queue.work.execute(()->{
                busy.countDown();
                try { done.await(); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
            });
            assert busy.await(3,java.util.concurrent.TimeUnit.SECONDS);
            queue.mic.execute(opened::countDown);
            assert opened.await(2,java.util.concurrent.TimeUnit.SECONDS) : "capture blocked by model warmup";
        } finally {
            done.countDown();
            queue.mic.shutdownNow();
            queue.work.shutdownNow();
        }
        BallPolicy b = new BallPolicy();
        assert !b.ready();
        b.editor(true,0x81);
        assert !b.ready();
        b.editor(true,1);
        assert b.ready();
        assert BallPolicy.position(540,540,162,36)==342;
        assert BallPolicy.position(-90,540,162,36)==36;
        assert BallPolicy.position(180,540,162,36)==180;
        assert BallPolicy.position(220,150,162,36)==0;
        assert !BallPolicy.cursorChanged(3,3,3,3);
        assert BallPolicy.cursorChanged(3,3,3,4);
        BallGesture g=new BallGesture();
        assert g.down()==BallGesture.Action.ARM;
        assert g.up(false,false)==BallGesture.Action.START_TAP;
        assert g.tapping() && g.hold()==BallGesture.Action.NONE;
        assert g.down()==BallGesture.Action.NONE;
        assert g.up(false,false)==BallGesture.Action.FINISH;
        assert !g.tapping() && g.up(false,false)==BallGesture.Action.NONE;
        g.down();
        assert g.hold()==BallGesture.Action.START_HOLD;
        assert g.up(true,false)==BallGesture.Action.FINISH;
        g.down();
        g.hold();
        assert g.up(true,true)==BallGesture.Action.CANCEL;
        g.down();
        assert g.move(true)==BallGesture.Action.DRAG;
        assert g.hold()==BallGesture.Action.NONE;
        assert g.up(true,false)==BallGesture.Action.DROP;
        g.down();
        g.cancel();
        assert g.hold()==BallGesture.Action.NONE && g.up(false,false)==BallGesture.Action.NONE;
        g.down(); g.up(false,false); g.cancel();
        assert !g.tapping() && g.down()==BallGesture.Action.ARM;
        g.cancel();
        long press=b.session.start();
        assert !b.session.finish(press,50,false);
        assert !b.deliver(press,true);
        press=b.session.start();
        assert !b.session.finish(press,400,true);
        assert !b.deliver(press,true);
        press=b.session.start();
        b.session.finish(press,400,false);
        b.editor(true,1); // other field, same input type
        assert !b.deliver(press,true);
        press=b.session.start();
        b.moved();
        assert !b.session.valid(press);
        press=b.session.start();
        b.editor(false,0); // lock, shutdown or binder loss
        assert !b.session.recording(press) && !b.deliver(press,true);
        b.editor(true,1);
        press=b.session.start();
        b.session.finish(press,400,false);
        assert !b.deliver(press,false);
        assert !b.deliver(press,true);
        press=b.session.start();
        b.session.finish(press,400,false);
        assert b.deliver(press,true) && !b.deliver(press,true);
        Session s = new Session();
        long token = s.start();
        assert token > 0;
        assert s.start() == -1;
        assert !s.finish(token, 90, false);
        assert !s.valid(token);
        token = s.start();
        assert !s.finish(token, 1000, true);
        assert !s.valid(token);
        token = s.start();
        assert s.finish(token, 1000, false);
        assert s.valid(token);
        s.cancel(); // changed field or hidden keyboard
        assert !s.valid(token);
        long next = s.start();
        assert !s.finish(token, 600, false);
        assert s.valid(next);
        assert s.finish(next, 400, false);
        assert s.consume(next);
        assert !s.consume(next);
        assert Session.sensitive(0x81) && Session.sensitive(0x91);
        assert Session.sensitive(0xe1) && Session.sensitive(0x12);
        assert Session.sensitive(0) && !Session.sensitive(0x20001);
        assert Session.clean("<|zh|>  你好\n世界  ").equals("你好 世界");
        assert !Session.voiced(new short[16000],16000);
        short[] speech = new short[4000];
        for (int i=0;i<speech.length;i++) speech[i]=(short)(i%2==0?600:-600);
        assert Session.voiced(speech,4000);
        assert !Session.speechText("<|Laughter|>。");
        assert Session.speechText("笑着说完这一句");
        assert Session.speechText("好");
        assert !Session.speechText("【笑声】");
        assert !Session.speechText("哈哈，哈哈！");
        assert !Session.speechText("[Laughter]");
        assert Session.speechText("笑声") && Session.speechText("哈");
        assert Session.speechText("哈哈，今天去哪里？");
        assert CloudAudio.MODELS[CloudAudio.DEFAULT].equals("TeleAI/TeleSpeechASR");
        assert CloudAudio.MODELS[0].equals("FunAudioLLM/SenseVoiceSmall");
        assert AudioFront.onlyLaugh(0.65,0.09);
        assert !AudioFront.onlyLaugh(0.65,0.82);
        assert AudioFront.parts(2400)==0 && AudioFront.parts(5120)==1;
        assert AudioFront.parts(160001)==2 && AudioFront.parts(320000)==3;
        short[] quiet=new short[16000];
        for(int i=3000;i<11000;i++) quiet[i]=(short)Math.round(Math.sin(i*0.15)*10);
        assert Session.voiced(quiet,quiet.length);
        quiet[15999]=32100;
        Session.boost(quiet,quiet.length);
        assert quiet[15999]>30000 && Math.abs(quiet[6500])>80;
        short[] noisy=new short[32001];
        java.util.Random rng=new java.util.Random(18);
        long before=0,after=0;
        for(int i=0;i<32000;i++){
            noisy[i]=(short)(rng.nextGaussian()*557+(i>=7000 && i<26000?Math.sin(i*0.115)*3604:0));
            if(i<6200) before+=noisy[i]*noisy[i];
        }
        noisy[32000]=777;
        AudioFront.prepare(noisy,32000);
        for(int i=0;i<6200;i++) after+=noisy[i]*noisy[i];
        assert after<0.52*before && noisy[32000]==777;
        assert !Session.voiced(noisy,6000);
        short[] soft=new short[8000];
        java.util.Arrays.fill(soft,(short)18);
        assert !Session.voiced(soft,soft.length);
        java.util.Arrays.fill(soft,0,4000,(short)0);
        assert Session.voiced(soft,soft.length);
        Session.boost(soft,soft.length);
        assert soft[6000]>160 && soft[0]==0;
        assert !CloudAudio.validKey("bad\r\nkey");
        assert CloudAudio.validKey("test-value");
        byte[] wav=CloudAudio.wav(soft,soft.length);
        assert wav.length==16044 && wav[0]=='R' && wav[8]=='W';
        assert java.nio.ByteBuffer.wrap(wav).order(java.nio.ByteOrder.LITTLE_ENDIAN).getInt(24)==16000;
        System.out.println("PASS: holds, cancellation, editor changes, passwords, silence and cleanup");
    }
}
