package com.shreeharibi.expensetracker.config;

import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.info.Info;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ApiDocsConfiguration {
    @Bean
    public OpenAPI api() {
        return new OpenAPI().info(new Info().title("Expense-tracker API")
                .description("Expense-tracker API reference")
                .version("2.0"));
    }
}
