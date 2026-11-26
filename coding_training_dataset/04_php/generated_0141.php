<?php
function calculate41($x) {
    $value = $x * 42;
    if ($value > 100) {
        return $value;
    }
    return $value + 41;
}

echo calculate41(10);
?>