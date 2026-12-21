import java.io.ByteArrayInputStream;
import java.io.FileInputStream;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import org.csstudio.display.builder.model.ModelPlugin;
import org.csstudio.display.builder.model.Widget;
import org.csstudio.display.builder.model.persist.ModelReader;
import org.phoebus.framework.preferences.PropertyPreferenceLoader;
import org.phoebus.ui.color.WidgetColor;
import org.phoebus.ui.color.WidgetColorService;

/** What Phoebus makes of a Genesis settings file's named colours (tests/test_colourblind_palette.py).
 *
 *  Loads the settings file as -settings does, then the colour file it names,
 *  as Phoebus does at start-up, and prints "name r,g,b" for the alarm and LED
 *  colours, for an LED that sets no colours of its own, and for a colour a
 *  .bob names ("OK") with other numbers.  Run from the repository root:
 *  java -cp "$PHOEBUS_HOME/lib/*" tests/phoebus/GenesisColorsCheck.java configs/phoebus/x.ini
 *  (Elena Long, 2026-12-21)
 */
public class GenesisColorsCheck {
    static String rgb(Object c) {
        WidgetColor w = (WidgetColor) c;
        return w.getRed() + "," + w.getGreen() + "," + w.getBlue();
    }

    public static void main(String[] args) throws Exception {
        try (var in = new FileInputStream(args[0])) {
            PropertyPreferenceLoader.load(in);
        }
        for (Method m : ModelPlugin.class.getDeclaredMethods())
            if (m.getName().equals("reloadConfigurationFiles") && m.getParameterCount() == 0) {
                m.setAccessible(true);
                m.invoke(null);
            }
        for (String n : new String[] {"OK", "MINOR", "MAJOR", "INVALID", "DISCONNECTED", "On", "Off"})
            System.out.println("named " + n + " " + rgb(WidgetColorService.getColor(n)));
        String bob = "<?xml version=\"1.0\" encoding=\"UTF-8\"?><display version=\"2.0.0\"><name>check</name>"
            + "<widget type=\"led\" version=\"2.0.0\"><name>DefaultLed</name><pv_name>loc://x</pv_name></widget>"
            + "<widget type=\"label\" version=\"2.0.0\"><name>NamedOK</name><text>x</text><foreground_color>"
            + "<color name=\"OK\" red=\"0\" green=\"255\" blue=\"0\" alpha=\"255\"/></foreground_color></widget>"
            + "</display>";
        var model = new ModelReader(new ByteArrayInputStream(bob.getBytes(StandardCharsets.UTF_8)), "check.bob")
            .readModel();
        for (Widget w : model.getChildren())
            for (var p : w.getProperties())
                if (p.getValue() instanceof WidgetColor && (p.getName().endsWith("on_color")
                        || p.getName().endsWith("off_color") || w.getName().equals("NamedOK")
                        && p.getName().equals("foreground_color")))
                    System.out.println("widget " + w.getName() + "." + p.getName() + " " + rgb(p.getValue()));
    }
}
