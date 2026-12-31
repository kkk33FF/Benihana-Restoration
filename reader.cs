using System;
using System.Collections;
using System.IO;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using VNTextPatch.Shared;
using VNTextPatch.Shared.Scripts;

class Params
{
    private const BindingFlags InstancePrivate = BindingFlags.Instance | BindingFlags.NonPublic;
    private const BindingFlags StaticPrivate = BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic;

    static void Main(string[] args)
    {
        Console.OutputEncoding = new UTF8Encoding(false);
        var assembly = typeof(ScriptLocation).Assembly;
        var scenarioType = assembly.GetType("VNTextPatch.Shared.Scripts.Yuris.YurisScenarioScript");

        if (args[0] == "pc")
        {
            assembly.GetType("VNTextPatch.Shared.Util.StringUtil")
                .GetField("SjisEncoding", StaticPrivate)
                .SetValue(null, Encoding.GetEncoding(936));
        }

        try
        {
            var folder = new FolderScriptCollection(Path.GetFullPath(args[0]), ".ybn", null);
            foreach (var path in Directory.GetFiles(args[0], "yst*.ybn"))
                ExportScript(scenarioType, folder, path);
        }
        catch (Exception error)
        {
            Console.Error.WriteLine(error);
            Environment.Exit(1);
        }
    }

    private static void ExportScript(Type scenarioType, FolderScriptCollection folder, string path)
    {
        var script = Activator.CreateInstance(scenarioType);
        scenarioType.GetMethod("Load").Invoke(script, new object[] {
            new ScriptLocation(folder, Path.GetFileName(path))
        });

        var key = Path.GetFileNameWithoutExtension(path);
        using (var writer = new StreamWriter(key + ".rows", false, new UTF8Encoding(false)))
        {
            foreach (ScriptString item in (IEnumerable)scenarioType.GetMethod("GetStrings").Invoke(script, null))
            {
                var text = Convert.ToBase64String(Encoding.UTF8.GetBytes(item.Text));
                writer.WriteLine(item.Type.ToString() + " " + text);
            }
        }

        Console.Write(key);
        foreach (IEnumerable group in (IEnumerable)scenarioType
            .GetMethod("GetStringAttributeGroups", InstancePrivate).Invoke(script, null))
        {
            foreach (object attribute in group)
            {
                Console.Write(" " + Offset(attribute));
                break;
            }
        }

        foreach (object attribute in (IEnumerable)scenarioType
            .GetMethod("GetAttributes", InstancePrivate).Invoke(script, null))
        {
            try
            {
                var value = (string)scenarioType.GetMethod("GetAttributeValue", InstancePrivate)
                    .Invoke(script, new object[] { attribute });
                if (value != null && Regex.IsMatch(value, @"^[A-Za-z0-9_./\\-]{1,70}$"))
                    Console.Write(" " + Offset(attribute) + ":" + value.Replace(" ", "").Replace("\n", "").Replace("\r", ""));
            }
            catch (TargetInvocationException)
            {
                // Some attributes are numeric or otherwise cannot be read as strings.
            }
        }
        Console.WriteLine();
    }

    private static object Offset(object attribute)
    {
        return attribute.GetType().GetField("DescriptorOffset").GetValue(attribute);
    }
}
