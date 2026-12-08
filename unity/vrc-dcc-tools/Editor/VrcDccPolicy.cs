using System;
using System.IO;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;

namespace VrcDcc.Tools.Editor
{
    [Serializable]
    internal sealed class VrcDccPolicyData
    {
        public int schema = 1;
        public string avatar = "";
        public string unity_root_name = "";
        public string body_token = "";
        public bool require_prefab_path = true;
        public string[] disable_mcp_tools = { "execute_code", "execute_csharp" };
        public string[] leftover_needles = Array.Empty<string>();
        public float? expected_hips_y;
        public float hips_slack = 0.05f;
        public int sku_quota = 1;
        public string nipple_smr_path = "";
        public string gogo_root_path = "";
    }

    internal static class VrcDccPolicy
    {
        static VrcDccPolicyData _cached;
        static string _cachedPath = "";
        static string _cachedRaw;
        static bool _invalid;
        static string _invalidReason = "";

        public static VrcDccPolicyData Current
        {
            get
            {
                Load();
                return _cached;
            }
        }

        public static string RootName
        {
            get
            {
                var n = Current != null ? Current.unity_root_name : "";
                if (string.IsNullOrEmpty(n) || n == "AVATAR_ID")
                    return "";
                return n;
            }
        }

        public static string BodyToken
        {
            get
            {
                var n = Current != null ? Current.body_token : "";
                return n ?? "";
            }
        }

        public static bool RequirePrefabPath
        {
            get { return Current == null || Current.require_prefab_path; }
        }

        public static bool IsInvalid
        {
            get
            {
                Load();
                return _invalid;
            }
        }

        public static string InvalidReason
        {
            get
            {
                Load();
                return _invalidReason ?? "";
            }
        }

        public static string NippleSmrPath
        {
            get
            {
                var n = Current != null ? Current.nipple_smr_path : "";
                return n != null ? n.Trim() : "";
            }
        }

        public static string GogoRootPath
        {
            get
            {
                var n = Current != null ? Current.gogo_root_path : "";
                return n != null ? n.Trim() : "";
            }
        }
        public static string[] LeftoverNeedles
        {
            get
            {
                var n = Current != null ? Current.leftover_needles : null;
                if (n == null || n.Length == 0)
                    return Array.Empty<string>();
                return n;
            }
        }

        internal static bool TryFiniteFloat(JToken token, out float value)
        {
            value = 0;
            if (token == null || (token.Type != JTokenType.Float && token.Type != JTokenType.Integer))
                return false;
            try { value = token.Value<float>(); }
            catch (Exception) { return false; }
            return !float.IsNaN(value) && !float.IsInfinity(value);
        }

        public static VrcDccPolicyData Load()
        {
            var path = ResolvePath();
            string raw;
            try { raw = string.IsNullOrEmpty(path) ? null : File.ReadAllText(path); }
            catch (Exception ex)
            {
                _cached = new VrcDccPolicyData();
                _cachedRaw = null; _cachedPath = "";
                _invalid=true; _invalidReason="POLICY read failed: "+ex.Message;
                return _cached;
            }
            if (_cached != null && path == _cachedPath && raw == _cachedRaw) return _cached;
            _cachedPath=path; _cachedRaw=raw; _invalid=false; _invalidReason="";
            if (raw == null) { _cached=new VrcDccPolicyData(); return _cached; }
            try
            {
                var obj=JObject.Parse(raw,new JsonLoadSettings { DuplicatePropertyNameHandling=DuplicatePropertyNameHandling.Error });
                if (obj["schema"]?.Type != JTokenType.Integer || obj.Value<int>("schema") != 1)
                    throw new InvalidDataException("POLICY schema must be integer 1");
                foreach (var key in new[]{"unity_root_name","body_token","nipple_smr_path","gogo_root_path"})
                    if(obj[key]!=null && obj[key].Type!=JTokenType.Null && obj[key].Type!=JTokenType.String)
                        throw new InvalidDataException("POLICY invalid string: "+key);
                if (obj["require_prefab_path"] != null && obj["require_prefab_path"].Type != JTokenType.Boolean)
                    throw new InvalidDataException("POLICY require_prefab_path must be boolean");
                if (obj["expected_hips_y"] != null && obj["expected_hips_y"].Type != JTokenType.Null &&
                    !TryFiniteFloat(obj["expected_hips_y"], out _))
                    throw new InvalidDataException("POLICY expected_hips_y must be a finite number or null");
                if (obj["hips_slack"] != null &&
                    (!TryFiniteFloat(obj["hips_slack"], out var slack) || slack < 0))
                    throw new InvalidDataException("POLICY hips_slack must be a finite nonnegative number");
                _cached = obj.ToObject<VrcDccPolicyData>() ?? new VrcDccPolicyData();
                if (_cached.schema != 1)
                {
                    _invalid = true;
                    _invalidReason = "POLICY schema must be 1";
                }
                else
                {
                    var tools = _cached.disable_mcp_tools;
                    if (tools != null)
                    {
                        for (var i = 0; i < tools.Length; i++)
                        {
                            if (string.IsNullOrEmpty(tools[i]))
                            {
                                _invalid = true;
                                _invalidReason = "POLICY disable_mcp_tools has an empty name";
                                break;
                            }
                            for (var j = 0; j < i; j++)
                            {
                                if (tools[j] == tools[i])
                                {
                                    _invalid = true;
                                    _invalidReason = "POLICY disable_mcp_tools duplicate";
                                    break;
                                }
                            }
                            if (_invalid) break;
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                Debug.LogWarning("[vrc-dcc] POLICY.json parse failed: " + ex.Message);
                _cached = new VrcDccPolicyData();
                _invalid = true;
                _invalidReason = ex.Message;
            }
            return _cached;
        }

        // Tool filtering is enforced by the station named client. Do not change
        // EditorPrefs (shared across projects) merely because this package loads.
        static string ResolvePath()
        {
            var data = Application.dataPath;
            if (string.IsNullOrEmpty(data))
                return "";
            var overlay = Path.Combine(data, "VrcDcc", "POLICY.json");
            if (File.Exists(overlay))
                return overlay;
            var pkg = Path.GetFullPath(Path.Combine(data, "..", "Packages", "com.vrc-dcc.tools", "POLICY.default.json"));
            if (File.Exists(pkg))
                return pkg;
            return "";
        }
    }
}
