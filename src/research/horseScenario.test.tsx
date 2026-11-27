import { expect, it } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";
import { HorseScenario } from "./Assessment";
const base={P_Clear:1,P_Carrier:0,P_Affected:0,Scenario_Type:"PRIOR_ONLY_SCENARIO",Founder_q:0};
it("preserves true zeros and explicitly labels missing distributions",()=>{
 expect(renderToStaticMarkup(<HorseScenario code="CA" scenario={base}/>)).toContain("100.00%");
 expect(renderToStaticMarkup(<HorseScenario code="CA"/>)).toContain("No scenario recorded");
});
it.each([NaN,-0.1,1.1,0.8,null])("withholds malformed distribution %s",v=>{
 const html=renderToStaticMarkup(<HorseScenario code="CA" scenario={{...base,P_Clear:v as number}}/>);
 expect(html).toContain("Incomplete or invalid");
 expect(html).not.toContain("rs-outcome");
});
