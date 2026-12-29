package app.qingyan.voice;

import android.content.Context;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.util.TypedValue;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.TextView;

final class Ui {
    static final int INK=0xff103736, MINT=0xff91f8cd, PAPER=0xfff1f5f4, GREEN=0xff096b59,
            TEXT=0xff193332, MUTED=0xff587570, WHITE=0xffffffff;

    static int dp(Context c, int units) {
        return Math.round(c.getResources().getDisplayMetrics().density * units);
    }

    static LinearLayout.LayoutParams size(int width, int height) {
        return new LinearLayout.LayoutParams(width, height);
    }

    static GradientDrawable round(Context c, int color, int radius) {
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(color);
        shape.setCornerRadius(dp(c,radius));
        return shape;
    }

    static TextView text(Context c, String label, int sp, int color, boolean bold) {
        TextView v = new TextView(c);
        v.setText(label);
        v.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp);
        v.setTextColor(color);
        v.setGravity(Gravity.CENTER_VERTICAL);
        if (bold) v.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        return v;
    }

    static TextView button(Context c, String label, Runnable action) {
        TextView v=text(c,label,14,GREEN,true);
        v.setGravity(Gravity.CENTER);
        v.setPadding(dp(c,9),0,dp(c,9),0);
        v.setMinHeight(dp(c,46));
        v.setBackground(round(c,0xffe6f5ee,12));
        v.setOnClickListener(view -> action.run());
        v.setFocusable(true);
        return v;
    }

    static LinearLayout row(Context c) {
        LinearLayout v = new LinearLayout(c);
        v.setOrientation(LinearLayout.HORIZONTAL);
        v.setGravity(Gravity.CENTER_VERTICAL);
        return v;
    }
}
