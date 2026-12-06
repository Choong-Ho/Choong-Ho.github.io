using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using IndependentDemo.Core;
using MmsWebLab;

internal static class Csv114Tests
{
    private static void Check(bool condition, string label)
    {
        if (!condition)
        {
            throw new InvalidOperationException(label);
        }
    }

    private static async Task<Exception[]> Errors(Task task)
    {
        try
        {
            await task;
            return Array.Empty<Exception>();
        }
        catch (Exception error)
        {
            return error is AggregateException aggregate
                ? aggregate.Flatten().InnerExceptions.ToArray()
                : new[] { error };
        }
    }

    public static async Task RunAsync()
    {
        bool baseline = Environment.GetEnvironmentVariable("MMS114_BASELINE") == "1";
        var state = new AnalysisState(640);
        var operation = new InvalidOperationException("CSV append");
        var cleanup = new InvalidOperationException("CSV clear");
        var commands = new List<string>();
        BrowserReportExportService service = null;
        Task close = null;
        service = new BrowserReportExportService(script =>
        {
            commands.Add(script);
            if (script.Contains(".push("))
            {
                close = service.CloseAsync();
                throw operation;
            }
            if (script.StartsWith("delete window."))
            {
                throw cleanup;
            }
        });
        var work = service.ExportAsync(state);
        var failures = await Errors(work);
        var closed = await Errors(close);
        Check(failures.Contains(operation) && failures.Contains(cleanup), "CSV114_OPERATION_AND_CLEANUP");
        Check(closed.Contains(operation) && closed.Contains(cleanup) && ReferenceEquals(close,service.CloseAsync()), "CSV114_CLOSE_DRAIN");
        Check(commands.Count == 3, "CSV114_EXACT_CLEAR");

        // A cancellation callback must not turn an unrelated OCE into normal close.
        var foreign = new OperationCanceledException(new CancellationToken(true));
        close = null;
        service = new BrowserReportExportService(script =>
        {
            if (script.Contains(".push("))
            {
                close = service.CloseAsync();
                throw foreign;
            }
        });
        var foreignErrors = await Errors(service.ExportAsync(state));
        var foreignClose = await Errors(close);
        bool retained = foreignErrors.Contains(foreign) && foreignClose.Contains(foreign);
        Check(retained == !baseline, "CSV114_FOREIGN_CANCELLATION");

        // Close during browser allocation must not emit another data chunk or publish.
        commands.Clear();
        service = new BrowserReportExportService(script =>
        {
            commands.Add(script);
            if (script.EndsWith("=[];"))
            {
                close = service.CloseAsync();
            }
        });
        await service.ExportAsync(state);
        await close;
        Check(commands.Count == (baseline ? 3 : 2), "CSV114_NO_POST_CANCEL_APPEND");
        Check(commands.Last().StartsWith("delete window."), "CSV114_CANCEL_CLEAR");

        // The exact product download script is exported for a real browser test.
        commands.Clear();
        service = new BrowserReportExportService(commands.Add);
        await service.ExportAsync(state);
        await service.CloseAsync();
        var publish = commands.Single(s => s.Contains("createObjectURL"));
        File.WriteAllText("verification/csv114-publish.js", publish);
        Console.WriteLine($"CORE114_CSV_PASS foreignPreserved={retained} postCancelAppend={baseline}");
    }
}
