-injars client.jar
-outjars client-obf.jar
-dontshrink
-dontoptimize
-dontwarn
-dontnote
-keep public class VaultClient {
    public static void main(java.lang.String[]);
}
-keepattributes *Annotation*,Signature,Exceptions,InnerClasses,EnclosingMethod,StackMapTable
