package app.qingyan.voice;

public final class PolicyTest {
    public static void main(String[] args) {
        BallPolicy b = new BallPolicy();
        assert !b.ready();
        b.editor(true,0x81);
        assert !b.ready();
        b.editor(true,1);
        assert b.ready();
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
